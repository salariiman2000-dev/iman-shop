"""تبدیل تاریخ میلادی به شمسی و بالعکس.

بر پایه الگوریتم دقیق تقویم جلالی (jalaali) — معتبر برای سال‌های ۱۱۷۸ تا ۱۶۳۳ شمسی.
"""

MONTH_NAMES = [
    "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
    "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند",
]

WEEKDAYS = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]

# سال‌های بخت‌آزمایی تقویم جلالی
_BREAKS = [
    -61, 9, 38, 199, 426, 686, 756, 818, 1111, 1181, 1210, 1635,
    2060, 2097, 2192, 2262, 2324, 2394, 2456, 3178,
]


def _div(a: int, b: int) -> int:
    """تقسیم صحیح با برش به سمت صفر (همان ‎~~(a/b)‎ در الگوریتم مرجع)."""
    quotient = a // b
    if a % b and (a < 0) != (b < 0):
        quotient += 1
    return quotient


def _mod(a: int, b: int) -> int:
    return a - _div(a, b) * b


def _jalal_cal(jy: int, without_leap: bool = False):
    """محاسبه سال کبیسی و روز اول فروردین."""
    bl = len(_BREAKS)
    gy = jy + 621
    leap_j = -14
    jp = _BREAKS[0]

    if jy < jp or jy >= _BREAKS[-1]:
        raise ValueError(f"سال شمسی خارج از بازه معتبر: {jy}")

    jump = 0
    for i in range(1, bl):
        jm = _BREAKS[i]
        jump = jm - jp
        if jy < jm:
            break
        leap_j += _div(jump, 33) * 8 + _div(_mod(jump, 33), 4)
        jp = jm
    n = jy - jp

    leap_j += _div(n, 33) * 8 + _div(_mod(n, 33) + 3, 4)
    if _mod(jump, 33) == 4 and jump - n == 4:
        leap_j += 1

    leap_g = _div(gy, 4) - _div((_div(gy, 100) + 1) * 3, 4) - 150
    march = 20 + leap_j - leap_g

    leap = 0
    if not without_leap:
        if jump - n < 6:
            n = n - jump + _div(jump + 4, 33) * 33
        leap = _mod(_mod(n + 1, 33) - 1, 4)
        if leap == -1:
            leap = 4
    return leap, gy, march


def _g2d(gy: int, gm: int, gd: int) -> int:
    """تعداد روزهای سپری‌شده از مبدأ تا تاریخ میلادی."""
    d = _div((gy + _div(gm - 8, 6) + 100100) * 1461, 4) \
        + _div(153 * _mod(gm + 9, 12) + 2, 5) + gd - 34840408
    return d - _div(_div(gy + 100100 + _div(gm - 8, 6), 100) * 3, 4) + 752


def _d2g(jdn: int):
    """تبدیل شماره روز به تاریخ میلادی."""
    j = 4 * jdn + 139361631
    j += _div(_div(4 * jdn + 183187720, 146097) * 3, 4) * 4 - 3908
    i = _div(_mod(j, 1461), 4) * 5 + 308
    gd = _div(_mod(i, 153), 5) + 1
    gm = _mod(_div(i, 153), 12) + 1
    gy = _div(j, 1461) - 100100 + _div(8 - gm, 6)
    return gy, gm, gd


def gregorian_to_jalali(gy: int, gm: int, gd: int) -> tuple[int, int, int]:
    """تبدیل تاریخ میلادی به شمسی."""
    jdn = _g2d(gy, gm, gd)
    jy = _d2g(jdn)[0] - 621
    leap, _gy, march = _jalal_cal(jy, without_leap=False)
    jdn1f = _g2d(gy, 3, march)
    k = jdn - jdn1f

    if k >= 0:
        if k <= 185:
            return jy, 1 + _div(k, 31), _mod(k, 31) + 1
        k -= 186
    else:
        # روزهای انتهای سال شمسی قبل
        jy -= 1
        k += 179
        if leap == 1:
            k += 1
    return jy, 7 + _div(k, 30), _mod(k, 30) + 1


def jalali_to_gregorian(jy: int, jm: int, jd: int) -> tuple[int, int, int]:
    """تبدیل تاریخ شمسی به میلادی."""
    _, gy, march = _jalal_cal(jy, without_leap=True)
    return _d2g(_g2d(gy, 3, march) + (jm - 1) * 31 - _div(jm, 7) * (jm - 7) + jd - 1)


def to_jalali(date) -> tuple[int, int, int]:
    """تاریخ (datetime یا date) به (سال، ماه، روز) شمسی."""
    return gregorian_to_jalali(date.year, date.month, date.day)


def format_jalali(date, with_time: bool = False, with_weekday: bool = False) -> str:
    """قالب‌بندی خوانا؛ مثال: «۲۱ فروردین ۱۴۰۵» یا با ساعت «... ۱۴:۳۰»."""
    if date is None:
        return ""
    jy, jm, jd = to_jalali(date)
    text = f"{jd} {MONTH_NAMES[jm - 1]} {jy}"
    if with_time and hasattr(date, "hour"):
        text += f"، {date.hour:02d}:{date.minute:02d}"
    if with_weekday and hasattr(date, "weekday"):
        # شنبه = روز اول هفته؛ در پایتون شنبه = weekday 5
        text = f"{WEEKDAYS[(date.weekday() + 2) % 7]}، {text}"
    return text
