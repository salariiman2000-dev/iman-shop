"""فرم‌های پشتیبانی."""
from django import forms

from .models import Ticket, TicketMessage


class TicketCreateForm(forms.Form):
    subject = forms.CharField(label="موضوع", max_length=200,
                             widget=forms.TextInput(attrs={"class": "form-input"}))
    category = forms.ChoiceField(label="دسته درخواست", choices=Ticket.CATEGORY_CHOICES,
                                 widget=forms.Select(attrs={"class": "form-input form-select"}))
    priority = forms.ChoiceField(label="اولویت", choices=Ticket.PRIORITY_CHOICES,
                                 initial="normal",
                                 widget=forms.Select(attrs={"class": "form-input form-select"}))
    order_number = forms.CharField(
        label="شماره سفارش (اختیاری — برای شکایت‌ها)", max_length=30, required=False,
        widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "IM-..."}),
    )
    body = forms.CharField(label="شرح درخواست", max_length=3000,
                           widget=forms.Textarea(attrs={"class": "form-input form-textarea",
                                                        "rows": 5}))
    attachment = forms.FileField(label="پیوست (اختیاری)", required=False)

    def clean_attachment(self):
        file = self.cleaned_data.get("attachment")
        if not file:
            return file
        from core.utils.validators import image_extension_validator, MaxImageSizeValidator

        image_extension_validator(file)
        MaxImageSizeValidator(max_mb=5)(file)
        return file


class TicketReplyForm(forms.Form):
    body = forms.CharField(label="پاسخ", max_length=3000,
                           widget=forms.Textarea(attrs={"class": "form-input form-textarea",
                                                        "rows": 4}))
    attachment = forms.FileField(label="پیوست (اختیاری)", required=False)

    def clean_attachment(self):
        file = self.cleaned_data.get("attachment")
        if not file:
            return file
        from core.utils.validators import image_extension_validator, MaxImageSizeValidator

        image_extension_validator(file)
        MaxImageSizeValidator(max_mb=5)(file)
        return file
