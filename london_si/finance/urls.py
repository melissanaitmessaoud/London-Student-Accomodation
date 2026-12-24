from django.urls import path

from . import views as v

urlpatterns = [
    path("invoices/", v.invoice_list, name="invoice_list"),
    path("invoices/reminders/", v.send_reminders, name="send_reminders"),
    path("invoices/<uuid:pk>/", v.invoice_detail, name="invoice_detail"),
    path("invoices/<uuid:pk>/pay/", v.invoice_pay, name="invoice_pay"),
    path("payments/", v.payment_list, name="payment_list"),
    path("payments/<uuid:pk>/", v.payment_detail, name="payment_detail"),
    path("payments/<uuid:pk>/cancel/", v.payment_cancel, name="payment_cancel"),
    path("balances/", v.balance_list, name="balance_list"),
    path("balances/<uuid:pk>/", v.student_account, name="student_account"),
    path("balances/<uuid:pk>/pay/", v.student_pay, name="student_pay"),
    path("deposits/", v.deposit_list, name="deposit_list"),
    path("deposits/<uuid:pk>/", v.deposit_detail, name="deposit_detail"),
    path("deposits/<uuid:pk>/collect/", v.deposit_collect, name="deposit_collect"),
    path("deposits/<uuid:pk>/settle/", v.deposit_settle, name="deposit_settle"),
]
