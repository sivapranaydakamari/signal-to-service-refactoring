from decimal import Decimal
from django.test import TestCase
from django.contrib.auth.models import User
from orders.models import Order, UserStats
from orders import services


class ServiceLayerTests(TestCase):
    """
    Tests for the service layer after signals have been removed.
    No signal teardown is needed here because the signal is not connected.
    """

    def test_create_order_creates_order_and_updates_stats(self):
        """The service function creates the order and updates stats explicitly."""
        user = User.objects.create_user('testuser', password='pwd')

        order = services.create_order(user=user, total=Decimal('150.00'))

        # Order was created correctly.
        self.assertIsInstance(order, Order)
        self.assertEqual(order.total, Decimal('150.00'))
        self.assertEqual(order.user, user)

        # UserStats were updated correctly.
        stats = UserStats.objects.get(user=user)
        self.assertEqual(stats.order_count, 1)
        self.assertEqual(stats.total_spent, Decimal('150.00'))

    def test_multiple_orders_accumulate_stats(self):
        """Calling the service multiple times accumulates the stats correctly."""
        user = User.objects.create_user('multiuser', password='pwd')

        services.create_order(user=user, total=Decimal('50.00'))
        services.create_order(user=user, total=Decimal('75.00'))

        stats = UserStats.objects.get(user=user)
        self.assertEqual(stats.order_count, 2)
        self.assertEqual(stats.total_spent, Decimal('125.00'))

    def test_direct_create_does_not_update_stats(self):
        """
        Proves the signal is disconnected: Order.objects.create() alone
        does NOT update UserStats — the service call is now mandatory.
        """
        user = User.objects.create_user('directuser', password='pwd')

        Order.objects.create(user=user, total=Decimal('50.00'))

        # No stats should exist because the signal is off and we didn't use the service.
        self.assertFalse(UserStats.objects.filter(user=user).exists())
