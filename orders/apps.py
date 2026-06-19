from django.apps import AppConfig


class OrdersConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'orders'

    def ready(self):
        # Signal import removed after Phase 3 refactoring.
        # Business logic now lives in orders/services.py.
        pass
