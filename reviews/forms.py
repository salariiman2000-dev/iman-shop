"""فرم‌های نظرات و پرسش‌ها."""
from django import forms
from django.core.exceptions import ValidationError

from core.utils.validators import (
    image_extension_validator,
    MaxImageSizeValidator,
    video_extension_validator,
)

from .models import Answer, Question, Review


class ReviewForm(forms.Form):
    """ثبت نظر با امتیاز و پیوست تصویر/ویدئو."""

    rating = forms.IntegerField(label="امتیاز", min_value=1, max_value=5,
                                widget=forms.HiddenInput(attrs={"id": "review-rating-input"}))
    title = forms.CharField(label="عنوان نظر", max_length=120, required=False)
    body = forms.CharField(label="متن نظر", max_length=2000,
                           widget=forms.Textarea(attrs={"rows": 4, "class": "form-input"}))

    def clean_rating(self):
        rating = self.cleaned_data["rating"]
        if not 1 <= rating <= 5:
            raise ValidationError("امتیاز باید بین ۱ تا ۵ باشد.")
        return rating


def validate_attachments(files, kind: str):
    """اعتبارسنجی نوع و حجم پیوست‌ها."""
    errors = []
    limit = 5 if kind == "image" else 20
    for file in files:
        name = (file.name or "").lower()
        if kind == "image":
            try:
                image_extension_validator(file)
                MaxImageSizeValidator(max_mb=5)(file)
            except ValidationError as err:
                errors.append(str(err.messages[0]))
        else:
            try:
                video_extension_validator(file)
                if file.size and file.size > 20 * 1024 * 1024:
                    errors.append("حجم ویدئو نباید از ۲۰ مگابایت بیشتر باشد.")
            except ValidationError as err:
                errors.append(str(err.messages[0]))
    if len(files) > limit:
        errors.append(f"حداکثر {limit} {'تصویر' if kind == 'image' else 'ویدئو'} مجاز است.")
    return errors


class QuestionForm(forms.Form):
    """پرسش درباره محصول."""

    body = forms.CharField(label="پرسش شما", max_length=600,
                           widget=forms.Textarea(attrs={"rows": 3, "class": "form-input"}))


class AnswerForm(forms.Form):
    """پاسخ به پرسش."""

    body = forms.CharField(label="پاسخ", max_length=1000,
                            widget=forms.Textarea(attrs={"rows": 3, "class": "form-input"}))
