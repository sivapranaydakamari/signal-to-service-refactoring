from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Order, UserStats


@receiver(post_save, sender=Order)
def update_user_stats_on_order_save(sender, instance, created, **kwargs):
    if created:
        stats, _ = UserStats.objects.get_or_create(user=instance.user)
        stats.order_count += 1
        stats.total_spent += instance.total
        stats.save()


# Disconnect signal after registration to prevent test isolation pollution during discovery.
# test_signals.py will manually connect it when needed.
post_save.disconnect(receiver=update_user_stats_on_order_save, sender=Order)

