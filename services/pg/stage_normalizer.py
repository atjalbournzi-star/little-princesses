# services/pg/stage_normalizer.py
# Canonical Stage Normalizer for Little Princesses ERP

CANONICAL_STAGES = ('cutting', 'sewing', 'embroidery', 'finishing')

CANONICAL_STAGE_NAMES = {
    'cutting': 'القص والتحضير ✂️',
    'sewing': 'مرحلة الخياطة 🪡',
    'embroidery': 'التطريز والشك ✨',
    'finishing': 'الفحص والتشطيب النهائي 🔍'
}


def normalize_canonical_stage(stage_str):
    """
    توحيد المسميات المترادفة إلى 4 مفاتيح معيارية موحدة:
    - cutting: القص والتحضير، القص والباترون، التفصيل
    - sewing: مرحلة الخياطة، الخياطة والتفصيل
    - embroidery: التطريز والشك، التطريز والشك اليدوي
    - finishing: الفحص والتشطيب النهائي، الكي والتشطيب النهائي
    مراحل التسليم والجاهزية ليست مراحل تشغيلية بأجر وتُرجع None.
    """
    if not stage_str:
        return None
    s = str(stage_str).replace('✂️', '').replace('🪡', '').replace('✨', '').replace('🔍', '').replace('📦', '').replace('🛍️', '').replace('✅', '').strip().lower()
    if any(k in s for k in ['تسليم', 'جاهز', 'ready', 'deliver']):
        return None
    if any(k in s for k in ['قص', 'باترون', 'تحضير', 'cut']):
        return 'cutting'
    if any(k in s for k in ['خياط', 'تفصيل', 'sew']):
        return 'sewing'
    if any(k in s for k in ['تطريز', 'شك', 'embroid']):
        return 'embroidery'
    if any(k in s for k in ['تشطيب', 'فحص', 'كي', 'finish', 'inspect']):
        return 'finishing'
    return None

STAGE_DUE_DATE_FIELDS = {
    'cutting': 'cutting_due_date',
    'sewing': 'sewing_due_date',
    'embroidery': 'embroidery_due_date',
    'finishing': 'finishing_due_date',
}

STAGE_WORKER_FIELDS = {
    'cutting': ('cutter_name', 'cutter_wage', 'فني قص وتفصيل'),
    'sewing': ('tailor_name', 'tailor_wage', 'خياط'),
    'embroidery': ('embroiderer_name', 'embroiderer_wage', 'فني تطريز وشك'),
    'finishing': ('finisher_name', 'finisher_wage', 'فني فحص وتشطيب'),
}

_ORDER_STATUS_RULES = (
    (('cut', 'قص'), 'قيد القص ✂️', 'Cutting', 20),
    (('sew', 'خياط'), 'قيد الخياطة 🪡', 'Sewing', 40),
    (('embroid', 'تطريز'), 'التطريز والشك ✨', 'Embroidery', 60),
    (('inspect', 'فحص'), 'الفحص والتشطيب 🔍', 'Inspection', 80),
    (('ready', 'جاهز'), 'جاهز للتسليم 🎁', 'Ready', 90),
    (('return', 'مرتجع'), 'مرتجع ↩️', None, None),
    (('deliver', 'تسليم'), 'تم التسليم للعميل ✔️', 'Delivered', 100),
)


def resolve_stage_due_date(record, cur_stage=None):
    stage = cur_stage if cur_stage is not None else (record.get('stage') or CANONICAL_STAGE_NAMES['cutting'])
    field = STAGE_DUE_DATE_FIELDS.get(normalize_canonical_stage(stage))
    return (record.get(field) if field else None) or record.get('due_date')


def resolve_order_status_label(raw_status):
    s = str(raw_status or '').strip()
    sl = s.lower()
    if s == 'Completed':
        return 'تم التسليم للعميل ✔️'
    for keys, label, _, _ in _ORDER_STATUS_RULES:
        if any(k in sl for k in keys):
            return label
    return 'قيد الخياطة 🪡'


def resolve_order_stage_update(raw_status):
    sl = str(raw_status or '').strip().lower()
    if sl == 'completed':
        return 'تم التسليم للعميل ✔️', 'Delivered', 100
    for keys, label, db_val, prog in _ORDER_STATUS_RULES:
        if db_val not in (None, 'Sewing') and any(k in sl for k in keys):
            return label, db_val, prog
    return 'قيد الخياطة 🪡', 'Sewing', 40
