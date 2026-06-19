from decimal import Decimal
from django.test import TestCase
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from orders.models import Order, UserStats
from orders.signals import update_user_stats_on_order_save


class SignalTrapTests(TestCase):
    """
    Tests that demonstrate the pitfalls of using signals for business logic.
    The signal is manually connected in setUp and disconnected in tearDown
    to show proper test isolation.
    """

    def setUp(self):
        # Manually connect the signal so we can test its behavior.
        post_save.connect(update_user_stats_on_order_save, sender=Order)

    def tearDown(self):
        # Disconnect after each test to prevent signal leakage into other tests.
        post_save.disconnect(receiver=update_user_stats_on_order_save, sender=Order)

    def test_signal_updates_stats_on_create(self):
        """The signal correctly updates UserStats when a single order is created."""
        user = User.objects.create_user('signaluser', password='pwd')
        Order.objects.create(user=user, total=Decimal('100.00'))

        stats = UserStats.objects.get(user=user)
        self.assertEqual(stats.order_count, 1)
        self.assertEqual(stats.total_spent, Decimal('100.00'))

    def test_bulk_update_bypasses_signal(self):
        """
        Proves that QuerySet.update() and bulk_create() bypass the post_save signal,
        leaving UserStats out of sync with the actual orders in the database.
        """
        user1 = User.objects.create_user('user1', password='pwd')
        user2 = User.objects.create_user('user2', password='pwd')

        # Create two orders for user1 via .create() — signal fires, stats are updated.
        Order.objects.create(user=user1, total=Decimal('10.00'))
        Order.objects.create(user=user1, total=Decimal('20.00'))

        stats1 = UserStats.objects.get(user=user1)
        self.assertEqual(stats1.order_count, 2)
        self.assertEqual(stats1.total_spent, Decimal('30.00'))

        # Create orders for user2 via bulk_create — signal does NOT fire.
        Order.objects.bulk_create([
            Order(user=user2, total=Decimal('50.00')),
            Order(user=user2, total=Decimal('50.00')),
        ])
        # No UserStats created for user2 because signal was bypassed.
        self.assertFalse(UserStats.objects.filter(user=user2).exists())

        # Reassign user2's orders to user1 via QuerySet.update() — signal does NOT fire.
        Order.objects.filter(user=user2).update(user=user1)

        # Refresh user1's stats from DB — they should be unchanged despite user1 now having 4 orders.
        stats1.refresh_from_db()
        self.assertEqual(stats1.order_count, 2)        # Still 2, not 4
        self.assertEqual(stats1.total_spent, Decimal('30.00'))  # Still 30, not 130

        # Confirm the DB actually has 4 orders for user1.
        self.assertEqual(Order.objects.filter(user=user1).count(), 4)
