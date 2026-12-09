"""工具核对逻辑：任务所需工具 vs 识别结果、作业前 vs 作业后。"""

# 主系统工具字典名 -> 识别模型类别名（模型未覆盖的留空）
ALIASES = {
    '套筒扳手': ('套筒',),
    '手动螺丝刀': ('螺丝刀',),
    '手动钢丝钳': ('老虎钳',),
    '手动扳手': ('活口扳手', '两用扳手'),
    '冲击电钻': (),
    '电动角磨机': (),
}

STATUS_TEXT = {
    'ok': '匹配',
    'short': '缺失',
    'missing': '缺失',
    'extra': '多出',
    'unsupported': '模型未覆盖',
}

REQUIRED_KEYS = ('label', 'required', 'detected', 'status')


def _targets(label: str) -> tuple:
    return ALIASES.get(label, (label,))


def compare_required(required: list, counts: dict) -> list:
    """对照任务所需工具，返回每项核对结果。"""
    rows = []
    covered = set()
    for item in required or []:
        if isinstance(item, dict):
            label = str(item.get('tool_name') or item.get('name') or '').strip()
            quantity = int(item.get('quantity') or 0)
        else:
            label = str(item).strip()
            quantity = 1
        if not label:
            continue

        targets = _targets(label)
        if not targets:
            rows.append({
                'label': label,
                'required': quantity,
                'detected': None,
                'status': 'unsupported',
            })
            continue

        covered.update(targets)
        detected = sum(int(counts.get(name, 0)) for name in targets)
        if detected < quantity:
            status = 'missing'
        elif detected > quantity:
            status = 'extra'
        else:
            status = 'ok'
        rows.append({
            'label': label,
            'required': quantity,
            'detected': detected,
            'status': status,
        })

    # 识别到但任务未要求的工具
    for name, count in sorted(counts.items()):
        if name in covered or count <= 0:
            continue
        rows.append({
            'label': name,
            'required': 0,
            'detected': int(count),
            'status': 'extra',
        })
    return rows


def compare_snapshots(before: dict, after: dict) -> list:
    """对照作业前/作业后识别结果，找出缺失与多出。"""
    rows = []
    for name in sorted(set(before) | set(after)):
        prev = int(before.get(name, 0))
        curr = int(after.get(name, 0))
        if curr < prev:
            status = 'missing'
        elif curr > prev:
            status = 'extra'
        else:
            status = 'ok'
        rows.append({'label': name, 'before': prev, 'after': curr, 'status': status})
    return rows


def abnormal_rows(rows: list) -> list:
    return [row for row in rows if row.get('status') in ('missing', 'short', 'extra')]


def describe_required(rows: list) -> str:
    abnormal = abnormal_rows(rows)
    unsupported = [row for row in rows if row['status'] == 'unsupported']
    if not rows:
        return '任务未指定所需工具，仅记录识别结果。'
    matched = sum(1 for row in rows if row['status'] == 'ok')
    if not abnormal:
        if matched == len(rows):
            text = f'所需工具全部匹配（{len(rows)} 项）'
        else:
            text = f'所需工具 {len(rows)} 项，{matched} 项匹配'
    else:
        parts = []
        for row in abnormal:
            if row['status'] in ('missing', 'short'):
                parts.append(f'缺 {row["label"]} {row["required"] - (row["detected"] or 0)} 件')
            else:
                extra = (row['detected'] or 0) - row['required']
                parts.append(f'多 {row["label"]} {extra} 件' if row['required'] else f'多出 {row["label"]} {row["detected"]} 件')
        text = '存在差异：' + '，'.join(parts)
    if unsupported:
        text += '；' + '、'.join(row['label'] for row in unsupported) + ' 不在模型识别类别中'
    return text + '。'


def describe_snapshots(rows: list) -> str:
    abnormal = abnormal_rows(rows)
    if not rows:
        return '无工具识别记录。'
    if not abnormal:
        return '作业前后工具数量一致，无缺失、无多出。'
    parts = []
    for row in abnormal:
        delta = row['after'] - row['before']
        if delta < 0:
            parts.append(f'缺失 {row["label"]} {abs(delta)} 件')
        else:
            parts.append(f'多出 {row["label"]} {delta} 件')
    return '；'.join(parts)
