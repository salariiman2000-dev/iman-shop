"""کلاینت درگاه پرداخت زیبال — بر پایه مستندات رسمی gateway.zibal.ir

برای درگاه تست، مقدار ZIBAL_MERCHANT را «zibal» بگذارید.
مبالغ در زیبال به «ریال» است؛ اگر ZIBAL_CURRENCY=toman باشد خودکار ×۱۰ می‌شود.
"""
import json
import logging
import urllib.request

from django.conf import settings

logger = logging.getLogger("iman.payments")

# کدهای نتیجه (بر اساس مستندات زیبال)
RESULT_MESSAGES = {
    100: "با موفقیت تأیید شد",
    102: "merchant یافت نشد",
    103: "merchant غیرفعال است",
    104: "merchant نامعتبر است",
    105: "مبلغ نامعتبر است",
    106: "آدرس بازگشت (callback) نامعتبر است",
    113: "مبلغ بیش از سقف مجاز است",
    201: "این تراکنش قبلاً تأیید شده است",
    202: "سفارش پرداخت نشده یا ناموفق بوده است",
    203: "شناسه پرداخت (trackId) نامعتبر است",
}


class ZibalError(Exception):
    """خطای ارتباط با درگاه زیبال."""

    def __init__(self, message: str, result: int | None = None):
        super().__init__(message)
        self.message = message
        self.result = result


class ZibalClient:
    """ارتباط REST با درگاه زیبال (ساده و بدون وابستگی بیرونی)."""

    def __init__(self, merchant: str | None = None):
        self.merchant = merchant or settings.ZIBAL_MERCHANT
        self.request_url = settings.ZIBAL_REQUEST_URL
        self.verify_url = settings.ZIBAL_VERIFY_URL
        self.start_url = settings.ZIBAL_START_URL

    def _post(self, url: str, payload: dict) -> dict:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url, data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            logger.exception("خطای ارتباط با زیبال")
            raise ZibalError(f"ارتباط با درگاه پرداخت برقرار نشد: {exc}") from exc

    def _to_rial(self, amount_toman: int) -> int:
        if settings.ZIBAL_CURRENCY.lower() == "rial":
            return int(amount_toman)
        return int(amount_toman) * 10

    # --- API ----------------------------------------------------------------
    def request_payment(self, *, amount_toman: int, callback_url: str,
                        order_number: str, description: str = "",
                        mobile: str = "") -> dict:
        """ایجاد درخواست پرداخت؛ خروجی شامل trackId است."""
        response = self._post(self.request_url, {
            "merchant": self.merchant,
            "amount": self._to_rial(amount_toman),
            "callbackUrl": callback_url,
            "description": description or f"پرداخت سفارش {order_number}",
            "orderId": order_number,
            **({"mobile": mobile} if mobile else {}),
        })
        result = int(response.get("result", 0))
        if result != 100:
            message = RESULT_MESSAGES.get(result, f"خطای درگاه (کد {result})")
            raise ZibalError(message, result)
        return response

    def verify_payment(self, track_id: str) -> dict:
        """تأیید تراکنش از سمت سرور."""
        response = self._post(self.verify_url, {
            "merchant": self.merchant,
            "trackId": str(track_id),
        })
        return response

    def payment_page_url(self, track_id: str) -> str:
        """آدرس صفحه پرداخت برای هدایت مشتری."""
        return self.start_url.format(track_id=track_id)

    @staticmethod
    def result_message(result_code) -> str:
        try:
            return RESULT_MESSAGES.get(int(result_code), f"کد نتیجه: {result_code}")
        except (TypeError, ValueError):
            return f"کد نتیجه: {result_code}"
