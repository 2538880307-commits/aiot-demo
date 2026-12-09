"""RK3588 NPU 工具识别：YOLO11 + RKNN + numpy 后处理。"""
import os
import time
from dataclasses import dataclass, field

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from rknn.api import RKNN

IMG_SIZE = (640, 640)

CLASSES = (
    '活口扳手', '示波器', '油壶', '铲子', '塞尺',
    '手摇把', '加封钳子', '医用钳', '转辙机钥匙', '插片',
    '扭力扳手', '扭力扳手盒', '测距仪', '手电筒', '两用扳手',
    '锤子', '尖嘴钳', '套筒', '卷尺', '老虎钳',
    '螺丝刀', '斜口钳', '禁动牌', '胶带', '笔',
)

COLORS = [
    (255, 56, 56), (255, 157, 151), (255, 112, 31), (255, 178, 29),
    (207, 210, 49), (72, 249, 10), (146, 204, 23), (61, 219, 134),
    (26, 147, 52), (0, 212, 187), (44, 153, 168), (19, 97, 173),
    (39, 57, 146), (53, 33, 202), (102, 65, 216), (190, 60, 216),
    (229, 65, 159), (235, 44, 87), (238, 70, 47), (246, 112, 71),
    (249, 155, 93), (244, 195, 48), (178, 219, 60), (101, 211, 73),
    (0, 185, 114),
]

FONT_CANDIDATES = (
    '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
    '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
    '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
)


@dataclass
class DetectionResult:
    items: list = field(default_factory=list)
    counts: dict = field(default_factory=dict)
    annotated: np.ndarray = None  # RGB
    elapsed: float = 0.0
    image_path: str = ''


def _load_font(size: int):
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:  # noqa: BLE001
                continue
    return ImageFont.load_default()


def _dfl(position: np.ndarray) -> np.ndarray:
    n, c, h, w = position.shape
    p_num = 4
    mc = c // p_num
    y = position.reshape(n, p_num, mc, h, w).astype(np.float32)
    y = np.exp(y - np.max(y, axis=2, keepdims=True))
    y /= np.sum(y, axis=2, keepdims=True)
    acc = np.arange(mc, dtype=np.float32).reshape(1, 1, mc, 1, 1)
    return (y * acc).sum(axis=2)


def _box_process(position: np.ndarray) -> np.ndarray:
    grid_h, grid_w = position.shape[2:4]
    col, row = np.meshgrid(np.arange(grid_w), np.arange(grid_h))
    col = col.reshape(1, 1, grid_h, grid_w)
    row = row.reshape(1, 1, grid_h, grid_w)
    grid = np.concatenate((col, row), axis=1)
    stride = np.array(
        [IMG_SIZE[1] // grid_h, IMG_SIZE[0] // grid_w], dtype=np.float32
    ).reshape(1, 2, 1, 1)

    pos = _dfl(position)
    box_xy = grid + 0.5 - pos[:, 0:2]
    box_xy2 = grid + 0.5 + pos[:, 2:4]
    return np.concatenate((box_xy * stride, box_xy2 * stride), axis=1)


def _nms_boxes(boxes: np.ndarray, scores: np.ndarray, nms_thresh: float) -> np.ndarray:
    x, y = boxes[:, 0], boxes[:, 1]
    w = boxes[:, 2] - boxes[:, 0]
    h = boxes[:, 3] - boxes[:, 1]
    areas = w * h
    order = scores.argsort()[::-1]
    keep = []

    while order.size > 0:
        i = order[0]
        keep.append(i)
        xx1 = np.maximum(x[i], x[order[1:]])
        yy1 = np.maximum(y[i], y[order[1:]])
        xx2 = np.minimum(x[i] + w[i], x[order[1:]] + w[order[1:]])
        yy2 = np.minimum(y[i] + h[i], y[order[1:]] + h[order[1:]])
        inter = np.maximum(0.0, xx2 - xx1 + 1e-5) * np.maximum(0.0, yy2 - yy1 + 1e-5)
        ovr = inter / (areas[i] + areas[order[1:]] - inter)
        inds = np.where(ovr <= nms_thresh)[0]
        order = order[inds + 1]

    return np.array(keep)


def _post_process(outputs, obj_thresh: float, nms_thresh: float):
    branches = 3
    pair_per_branch = len(outputs) // branches
    boxes, classes_conf, scores = [], [], []

    for i in range(branches):
        boxes.append(_box_process(outputs[pair_per_branch * i]))
        classes_conf.append(outputs[pair_per_branch * i + 1])
        scores.append(np.ones_like(outputs[pair_per_branch * i + 1][:, :1], dtype=np.float32))

    def flatten(arr):
        ch = arr.shape[1]
        return arr.transpose(0, 2, 3, 1).reshape(-1, ch)

    boxes = np.concatenate([flatten(b) for b in boxes])
    classes_conf = np.concatenate([flatten(c) for c in classes_conf])
    scores = np.concatenate([flatten(s) for s in scores]).reshape(-1)

    class_max = np.max(classes_conf, axis=-1)
    class_ids = np.argmax(classes_conf, axis=-1)
    keep_idx = np.where(class_max * scores >= obj_thresh)[0]
    boxes = boxes[keep_idx]
    classes = class_ids[keep_idx]
    scores = (class_max * scores)[keep_idx]

    out_boxes, out_classes, out_scores = [], [], []
    for cls in np.unique(classes):
        inds = np.where(classes == cls)[0]
        keep = _nms_boxes(boxes[inds], scores[inds], nms_thresh)
        if keep.size:
            out_boxes.append(boxes[inds][keep])
            out_classes.append(classes[inds][keep])
            out_scores.append(scores[inds][keep])

    if not out_boxes:
        return None, None, None

    return (
        np.concatenate(out_boxes),
        np.concatenate(out_classes),
        np.concatenate(out_scores),
    )


class ToolDetector:
    """模型只加载一次，推理串行调用（由界面保证不并发）。"""

    def __init__(self, model_path: str = None, conf: float = None, nms: float = None):
        from config import CONFIG

        self.model_path = model_path or CONFIG.MODEL_PATH
        self.conf = conf if conf is not None else CONFIG.CONF_THRESHOLD
        self.nms = nms if nms is not None else CONFIG.NMS_THRESHOLD
        self._rknn = None

    @property
    def loaded(self) -> bool:
        return self._rknn is not None

    def load(self) -> None:
        if self._rknn is not None:
            return
        if not os.path.exists(self.model_path):
            raise FileNotFoundError(f'找不到模型文件：{self.model_path}')

        last_error = None
        # NPU 偶发初始化失败（驱动忙、内存紧张）时重试一次
        for attempt in range(2):
            rknn = RKNN()
            try:
                if rknn.load_rknn(self.model_path) != 0:
                    raise RuntimeError('RKNN 模型加载失败')
                if rknn.init_runtime(target='rk3588') != 0:
                    raise RuntimeError('NPU 运行时初始化失败')
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                try:
                    rknn.release()
                except Exception:  # noqa: BLE001
                    pass
                if attempt == 0:
                    time.sleep(0.5)
                    continue
                raise RuntimeError(
                    f'NPU 初始化失败（{last_error}）。请确认 NPU 未被其他程序占用、系统内存充足后重试'
                ) from last_error
            self._rknn = rknn
            return

    def release(self) -> None:
        if self._rknn is not None:
            self._rknn.release()
            self._rknn = None

    def detect(self, image_path: str) -> DetectionResult:
        start = time.time()
        self.load()

        image = cv2.imread(image_path)
        if image is None:
            raise RuntimeError(f'图片读取失败：{image_path}')

        height, width = image.shape[:2]
        ratio = min(IMG_SIZE[0] / height, IMG_SIZE[1] / width)
        new_w, new_h = int(round(width * ratio)), int(round(height * ratio))
        pad_w, pad_h = (IMG_SIZE[1] - new_w) / 2, (IMG_SIZE[0] - new_h) / 2

        resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        top, bottom = int(round(pad_h - 0.1)), int(round(pad_h + 0.1))
        left, right = int(round(pad_w - 0.1)), int(round(pad_w + 0.1))
        padded = cv2.copyMakeBorder(
            resized, top, bottom, left, right, cv2.BORDER_CONSTANT, value=(0, 0, 0)
        )
        input_data = cv2.cvtColor(padded, cv2.COLOR_BGR2RGB)

        outputs = self._rknn.inference([input_data])
        boxes, classes, scores = _post_process(outputs, self.conf, self.nms)

        items = []
        annotated = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        if boxes is not None:
            real_boxes = boxes.copy()
            real_boxes[:, [0, 2]] = (real_boxes[:, [0, 2]] - pad_w) / ratio
            real_boxes[:, [1, 3]] = (real_boxes[:, [1, 3]] - pad_h) / ratio
            real_boxes[:, [0, 2]] = np.clip(real_boxes[:, [0, 2]], 0, width)
            real_boxes[:, [1, 3]] = np.clip(real_boxes[:, [1, 3]], 0, height)

            annotated = self._draw(annotated, real_boxes, scores, classes)

            for box, score, cls in zip(real_boxes, scores, classes):
                cls_id = int(cls)
                name = CLASSES[cls_id] if cls_id < len(CLASSES) else str(cls_id)
                items.append({
                    'name': name,
                    'confidence': round(float(score), 3),
                    'box': [int(v) for v in box],
                })

        items.sort(key=lambda item: item['confidence'], reverse=True)
        counts = {}
        for item in items:
            counts[item['name']] = counts.get(item['name'], 0) + 1

        return DetectionResult(
            items=items,
            counts=counts,
            annotated=annotated,
            elapsed=time.time() - start,
            image_path=image_path,
        )

    @staticmethod
    def _draw(rgb: np.ndarray, boxes, scores, classes) -> np.ndarray:
        image = Image.fromarray(rgb)
        draw = ImageDraw.Draw(image)
        font = _load_font(20)

        for box, score, cls in zip(boxes, scores, classes):
            cls_id = int(cls)
            color = COLORS[cls_id % len(COLORS)]
            x1, y1, x2, y2 = [int(v) for v in box]
            name = CLASSES[cls_id] if cls_id < len(CLASSES) else str(cls_id)
            label = f'{name} {score:.2f}'

            draw.rectangle([(x1, y1), (x2, y2)], outline=color, width=3)
            text_box = draw.textbbox((x1, max(0, y1 - 24)), label, font=font)
            draw.rectangle(text_box, fill=color)
            draw.text((x1, max(0, y1 - 24)), label, font=font, fill=(255, 255, 255))

        return np.array(image)
