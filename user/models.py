from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator


# ======================================================================
# 1. DEVICE USER
# ======================================================================
class DeviceUser(models.Model):
    """
    Represents a user identified by a unique device ID.
    No email/password system is used — authentication is device-based only.
    """

    device_id = models.CharField(max_length=255, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_active = models.DateTimeField(auto_now=True)
    is_blocked = models.BooleanField(default=False)

    class Meta:
        db_table = 'device_user'
        ordering = ['-created_at']

    def __str__(self):
        return f"DeviceUser({self.device_id[:20]}...)"

    # --------------------------------------
    # Subscription utility methods
    # --------------------------------------
    def has_active_subscription(self):
        return self.subscriptions.filter(
            is_active=True,
            end_date__gte=timezone.now()
        ).exists()

    def get_active_subscription(self):
        return self.subscriptions.filter(
            is_active=True,
            end_date__gte=timezone.now()
        ).first()


# ======================================================================
# 2. DEVICE CREDIT WALLET
# ======================================================================
class DeviceCredit(models.Model):
    """
    Each user has one credit wallet.
    Tracks the total number of credits a user has available.
    """

    user = models.OneToOneField(
        DeviceUser,
        on_delete=models.CASCADE,
        related_name='credit_balance'
    )
    credits = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'device_credit'

    def __str__(self):
        return f"Credits({self.user.device_id[:20]}...): {self.credits}"

    def add_credits(self, amount, reason='ADMIN'):
        self.credits += amount
        self.save()
        CreditTransaction.objects.create(
            user=self.user,
            amount=amount,
            reason=reason
        )

    def deduct_credits(self, amount, reason='IMAGE_ENHANCE'):
        if self.credits < amount:
            raise ValueError("Insufficient credits")
        self.credits -= amount
        self.save()
        CreditTransaction.objects.create(
            user=self.user,
            amount=-amount,
            reason=reason
        )


# ======================================================================
# 3. SUBSCRIPTION PLAN
# ======================================================================
class SubscriptionPlan(models.Model):
    """
    Defines available subscription plans (e.g., Weekly, Monthly, Yearly).
    """

    name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    duration_days = models.IntegerField()
    description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'subscription_plan'
        ordering = ['price']

    def __str__(self):
        return f"{self.name} - ${self.price}"


# ======================================================================
# 4. USER SUBSCRIPTION
# ======================================================================
class DeviceSubscription(models.Model):
    """
    Tracks all subscription purchases by users.
    Each entry is one subscription purchase instance.
    """

    user = models.ForeignKey(
        DeviceUser,
        on_delete=models.CASCADE,
        related_name='subscriptions'
    )
    plan = models.ForeignKey(
        SubscriptionPlan,
        on_delete=models.CASCADE,
        related_name='subscriptions'
    )
    start_date = models.DateTimeField(default=timezone.now)
    end_date = models.DateTimeField()
    is_active = models.BooleanField(default=True)
    platform_transaction_id = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        db_table = 'device_subscription'
        ordering = ['-start_date']

    def __str__(self):
        return f"{self.user.device_id[:20]}... - {self.plan.name}"

    def save(self, *args, **kwargs):
        if not self.end_date:
            from datetime import timedelta
            self.end_date = self.start_date + timedelta(days=self.plan.duration_days)
        super().save(*args, **kwargs)

    def deactivate_if_expired(self):
        if self.is_active and self.end_date < timezone.now():
            self.is_active = False
            self.save()


# ======================================================================
# 5. DAILY CREDIT CLAIM
# ======================================================================
class DailyCreditClaim(models.Model):
    """
    Tracks daily credit rewards.
    Prevents users from claiming free credits more than once per day.
    """

    user = models.ForeignKey(
        DeviceUser,
        on_delete=models.CASCADE,
        related_name='daily_claims'
    )
    date = models.DateField(default=timezone.now)
    credits_given = models.IntegerField(default=0)

    class Meta:
        db_table = 'daily_credit_claim'
        unique_together = ['user', 'date']
        ordering = ['-date']

    def __str__(self):
        return f"{self.user.device_id[:20]}... - {self.date}"


# ======================================================================
# 6. CREDIT TRANSACTION HISTORY
# ======================================================================
class CreditTransaction(models.Model):
    """
    Stores credit movement logs.
    """

    REASON_CHOICES = [
        ('DAILY_REWARD', 'Daily Reward'),
        ('IMAGE_ENHANCE', 'Image Enhancement'),
        ('SUBSCRIPTION', 'Subscription'),
        ('ADMIN', 'Admin Action'),
    ]

    user = models.ForeignKey(
        DeviceUser,
        on_delete=models.CASCADE,
        related_name='credit_transactions'
    )
    amount = models.IntegerField()
    reason = models.CharField(max_length=20, choices=REASON_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'credit_transaction'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.device_id[:20]}... - {self.amount} ({self.reason})"


# ======================================================================
# 7. IMAGE ENHANCEMENT JOB
# ======================================================================
class ImageEnhancementJob(models.Model):
    """
    Tracks AI image enhancement requests (HD, Face Restore, Upscale, etc.).
    """

    ENHANCEMENT_TYPE_CHOICES = [
        ('HD', 'HD Enhancement'),
        ('FACE', 'Face Restoration'),
        ('OLD_RESTORE', 'Old Photo Restoration'),
        ('UPSCALE', 'AI Upscaling'),
    ]

    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('PROCESSING', 'Processing'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
    ]

    user = models.ForeignKey(
        DeviceUser,
        on_delete=models.CASCADE,
        related_name='enhancement_jobs'
    )
    input_image = models.ImageField(upload_to='input_images/%Y/%m/%d/')
    output_image = models.ImageField(upload_to='output_images/%Y/%m/%d/', blank=True, null=True)
    enhancement_type = models.CharField(max_length=20, choices=ENHANCEMENT_TYPE_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    credit_used = models.IntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = 'image_enhancement_job'
        ordering = ['-created_at']

    def __str__(self):
        return f"Job {self.id} - {self.enhancement_type} ({self.status})"

    def mark_completed(self, output_image_path):
        self.status = 'COMPLETED'
        self.output_image = output_image_path
        self.completed_at = timezone.now()
        self.save()

    def mark_failed(self):
        self.status = 'FAILED'
        self.completed_at = timezone.now()
        self.save()
