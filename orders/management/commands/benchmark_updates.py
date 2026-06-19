import time
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.db.models import F
from django.db.models.signals import post_save
from orders.models import Order, UserStats
from orders.signals import update_user_stats_on_order_save


NUM_ORDERS = 1000
ORDER_TOTAL = Decimal('10.50')


class Command(BaseCommand):
    help = 'Benchmarks signal-based vs optimized service-based order creation.'

    def handle(self, *args, **options):
        signal_time = self._run_signal_approach()
        service_time = self._run_service_approach()

        speedup = signal_time / service_time if service_time > 0 else 0

        self.stdout.write(f"Signal approach time: {signal_time:.4f}s")
        self.stdout.write(f"Optimized service time: {service_time:.4f}s")
        self.stdout.write(f"Speedup factor: {speedup:.2f}x")

    def _run_signal_approach(self):
        """
        Simulates the signal approach: creates orders one by one in a loop.
        Each Order.objects.create() triggers the signal which then queries
        and updates UserStats — the classic N+1 problem.
        """
        User.objects.filter(username='signal_user').delete()
        user = User.objects.create_user('signal_user', password='pwd')

        post_save.connect(update_user_stats_on_order_save, sender=Order)
        start = time.time()

        for _ in range(NUM_ORDERS):
            Order.objects.create(user=user, total=ORDER_TOTAL)

        elapsed = time.time() - start
        post_save.disconnect(update_user_stats_on_order_save, sender=Order)
        user.delete()
        return elapsed

    def _run_service_approach(self):
        """
        Optimized approach: bulk_create all orders in one query, then update
        UserStats with a single database UPDATE using F() expressions.
        """
        User.objects.filter(username='service_user').delete()
        user = User.objects.create_user('service_user', password='pwd')

        start = time.time()

        orders = [Order(user=user, total=ORDER_TOTAL) for _ in range(NUM_ORDERS)]
        Order.objects.bulk_create(orders)

        total_spent = ORDER_TOTAL * NUM_ORDERS
        stats, _ = UserStats.objects.get_or_create(user=user)
        UserStats.objects.filter(user=user).update(
            order_count=F('order_count') + NUM_ORDERS,
            total_spent=F('total_spent') + total_spent,
        )

        elapsed = time.time() - start
        user.delete()
        return elapsed
