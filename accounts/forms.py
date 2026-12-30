"""فرم‌های حساب کاربری."""
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from core.utils.text import to_english_digits
from core.utils.validators import iran_postal_validator

from .models import Address

User = get_user_model()


class StyledFormMixin:
    """افزودن کلاس‌های CSS به فیلدها به‌صورت یکجا."""

    INPUT_CSS = "form-input"
    TEXTAREA_CSS = "form-input form-textarea"
    SELECT_CSS = "form-input form-select"
    CHECKBOX_CSS = "form-checkbox"
    FILE_CSS = "form-file"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            name = widget.__class__.__name__
            if name == "HiddenInput":
                continue
            if "Checkbox" in name:
                css = self.CHECKBOX_CSS
            elif "Textarea" in name:
                css = self.TEXTAREA_CSS
            elif "Select" in name:
                css = self.SELECT_CSS
            elif "File" in name:
                css = self.FILE_CSS
            else:
                css = self.INPUT_CSS
            widget.attrs.setdefault("class", css)
            if field.required:
                widget.attrs.setdefault("aria-required", "true")


class RegisterForm(StyledFormMixin, forms.Form):
    """فرم ثبت‌نام با ایمیل."""

    email = forms.EmailField(
        label="ایمیل",
        widget=forms.EmailInput(attrs={"placeholder": "example@mail.com", "autocomplete": "email"}),
    )
    first_name = forms.CharField(label="نام", max_length=50, required=False)
    last_name = forms.CharField(label="نام خانوادگی", max_length=50, required=False)
    password1 = forms.CharField(
        label="رمز عبور", strip=False,
        widget=forms.PasswordInput(attrs={"placeholder": "حداقل ۸ کاراکتر", "autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label="تکرار رمز عبور", strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email=email).exists():
            raise ValidationError("این ایمیل قبلاً ثبت‌نام کرده است. وارد شوید.")
        return email

    def clean(self):
        data = super().clean()
        if data.get("password1") and data.get("password1") != data.get("password2"):
            self.add_error("password2", "رمزهای عبور یکسان نیستند.")
        elif data.get("password1"):
            validate_password(data["password1"], User(email=data.get("email", "")))
        return data


class LoginForm(StyledFormMixin, forms.Form):
    """فرم ورود."""

    email = forms.EmailField(
        label="ایمیل", widget=forms.EmailInput(attrs={"autocomplete": "email", "autofocus": "true"}),
    )
    password = forms.CharField(
        label="رمز عبور", strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )
    remember = forms.BooleanField(label="مرا به خاطر بسپار", required=False, initial=True)


class ResetRequestForm(StyledFormMixin, forms.Form):
    """درخواست بازیابی رمز عبور."""

    email = forms.EmailField(
        label="ایمیل", widget=forms.EmailInput(attrs={"placeholder": "example@mail.com"}),
    )


class ResetPasswordForm(StyledFormMixin, forms.Form):
    """تعیین رمز عبور جدید."""

    password1 = forms.CharField(label="رمز عبور جدید", strip=False,
                                widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="تکرار رمز عبور جدید", strip=False,
                                widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def clean(self):
        data = super().clean()
        if data.get("password1") and data.get("password1") != data.get("password2"):
            self.add_error("password2", "رمزهای عبور یکسان نیستند.")
        elif data.get("password1"):
            validate_password(data["password1"])
        return data


class ProfileForm(StyledFormMixin, forms.ModelForm):
    """ویرایش اطلاعات شخصی."""

    class Meta:
        model = User
        fields = ["first_name", "last_name", "phone", "avatar"]
        labels = {"phone": "موبایل"}


class AddressForm(StyledFormMixin, forms.ModelForm):
    """افزودن/ویرایش آدرس."""

    class Meta:
        model = Address
        fields = ["title", "receiver_name", "phone", "province", "city", "postal_code", "line", "is_default"]
        widgets = {
            "line": forms.Textarea(attrs={"rows": 3}),
        }

    def clean_postal_code(self):
        return to_english_digits(self.cleaned_data["postal_code"])

    def clean_phone(self):
        return to_english_digits(self.cleaned_data["phone"])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["postal_code"].validators.append(iran_postal_validator)
