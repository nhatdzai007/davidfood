from django import forms
from apps.core.forms import StyledFormMixin
from apps.accounts.models import Address


class CheckoutForm(StyledFormMixin, forms.Form):
    address = forms.ModelChoiceField(label='Địa chỉ nhận hàng', queryset=Address.objects.none())
    # Comma-separated: one DavidFood code, one shop code and one free-delivery code can be used together.
    voucher = forms.CharField(label='Mã giảm giá', max_length=200, required=False,
                              help_text='Dùng cùng lúc được 1 mã DavidFood, 1 mã của quán và 1 mã freeship (cách nhau bằng dấu phẩy).')
    note = forms.CharField(label='Ghi chú giao hàng', required=False, max_length=1000, widget=forms.Textarea)
    method = forms.ChoiceField(label='Phương thức thanh toán', initial='cod',
                               widget=forms.RadioSelect(attrs={'class': 'payment-radio'}))
    token = forms.UUIDField(widget=forms.HiddenInput)

    def __init__(self, user, *args, **kwargs):
        from .services import payment_methods
        super().__init__(*args, **kwargs)
        self.fields['address'].queryset = user.addresses.all()
        self.fields['method'].choices = list(payment_methods().items())
