"""منطق پرداخت: شروع، تأیید و جلوگیری از پرداخت تکراری."""
import logging

from django.db import transaction
from django.utils import timezone

from orders.models import Order
from orders.services import complete_order

from .models import Payment
from .zibal import ZibalClient, ZibalError

logger = logging.getLogger("iman.payments")


class PaymentError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def _callback_url(request=None) -> str:
    from django.conf import settings

    base = settings.SITE_URL
    return f"{base}/payment/zibal/callback/"


@transaction.atomic
def start_gateway_payment(order: Order, request=None) -> str:
    """ایجاد پرداخت و آدرس صفحه درگاه؛ در خطا، پرداخت ناموفق ثبت می‌شود."""
    if order.payable_amount <= 0:
        raise PaymentError("مبلغ قابل پرداخت صفر است.")
    if order.payments.filter(status=Payment.STATUS_SUCCESS).exists():
        raise PaymentError("این سفارش قبلاً پرداخت شده است.")

    payment = Payment.objects.create(
        order=order, amount=order.payable_amount, method=Payment.METHOD_ZIBAL,
    )
    client = ZibalClient()
    try:
        response = client.request_payment(
            amount_toman=order.payable_amount,
            callback_url=_callback_url(request),
            order_number=order.number,
            mobile=order.user.phone or "",
        )
    except ZibalError as exc:
        payment.status = Payment.STATUS_FAILED
        payment.result_message = exc.message
        payment.save(update_fields=["status", "result_message"])
        raise PaymentError(exc.message) from exc

    payment.track_id = str(response["trackId"])
    payment.save(update_fields=["track_id"])
    logger.info("پرداخت %s برای سفارش %s آغاز شد", payment.track_id, order.number)
    return client.payment_page_url(payment.track_id)


@transaction.atomic
def verify_gateway_payment(track_id: str) -> Payment:
    """تأیید سمت سرور پس از بازگشت از درگاه — ضد تکرار."""
    payment = (
        Payment.objects.select_related("order", "order__user")
        .filter(track_id=str(track_id))
        .first()
    )
    if payment is None:
        raise PaymentError("تراکنش یافت نشد.")

    # پرداخت قبلاً تأیید شده؛ نتیجه را بدون تأیید مجدد برگردان (idempotent)
    if payment.status == Payment.STATUS_SUCCESS:
        return payment

    client = ZibalClient()
    response = client.verify_payment(track_id)
    result = int(response.get("result", 0))
    payment.result_code = result
    payment.result_message = ZibalClient.result_message(result)
    payment.raw_response = {
        key: value for key, value in response.items()
        if key in ("paid", "amount", "result", "status", "refNumber", "cardNumber", "message", "orderId")
    }

    # بررسی صحت مبلغ اعلامی درگاه با مبلغ سفارش (ریال → تومان)
    gateway_amount_rial = int(response.get("amount") or 0)
    expected_rial = payment.amount * (10 if _currency_is_toman() else 1)
    if result == 100 and gateway_amount_rial and gateway_amount_rial != expected_rial:
        logger.error(
            "عدم تطابق مبلغ درگاه %s با سفارش %s", gateway_amount_rial, payment.order.number
        )
        result = -1  # اختلاف مبلغ — رد پرداخت

    if result == 100:
        payment.status = Payment.STATUS_SUCCESS
        payment.verified_at = timezone.now()
        payment.ref_number = str(response.get("refNumber") or "")
        card = str(response.get("cardNumber") or "")
        payment.card_masked = f"****{card[-4:]}" if len(card) >= 4 else ""
        payment.save()
        complete_order(payment.order)
        logger.info("پرداخت %s تأیید شد", track_id)
    elif result == 201:
        # قبلاً تأیید شده؛ وضعیت را همگام می‌کنیم (بدون تکمیل مجدد)
        payment.status = Payment.STATUS_SUCCESS
        payment.verified_at = timezone.now()
        payment.ref_number = str(response.get("refNumber") or "")
        payment.save()
        if payment.order.status == Order.STATUS_PENDING_PAYMENT:
            complete_order(payment.order)
    elif int(response.get("status", 0)) == 2 or result == 202:
        payment.status = Payment.STATUS_CANCELED
        payment.save()
        _notify_failed(payment)
    else:
        payment.status = Payment.STATUS_FAILED
        payment.save()
        _notify_failed(payment)
    return payment


def _currency_is_toman() -> bool:
    from django.conf import settings

    return settings.ZIBAL_CURRENCY.lower() != "rial"


def _notify_failed(payment: Payment) -> None:
    from notifications.services import send_email

    order = payment.order
    if order.status != Order.STATUS_CANCELED:
        send_email(
            to=order.user.email,
            template="payment_failed",
            subject=f"پرداخت سفارش {order.number} ناموفق بود",
            context={"user": order.user, "order": order, "payment": payment},
            log_key=f"payment_failed:{payment.pk}",
        )
