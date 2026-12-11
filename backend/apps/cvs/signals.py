from django.dispatch import Signal

cv_uploaded = Signal()
cv_parsed = Signal()
cv_deleted = Signal()
cv_replaced = Signal()
