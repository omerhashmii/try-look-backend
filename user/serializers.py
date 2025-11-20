from rest_framework import serializers
from django.utils import timezone
from .models import (
    DeviceUser,
    DeviceCredit,
    SubscriptionPlan,
    DeviceSubscription,
    DailyCreditClaim,
    CreditTransaction,
    ImageEnhancementJob
)


# ======================================================================
# 1. DeviceUser Serializer
# ======================================================================
class DeviceUserSerializer(serializers.ModelSerializer):
    """
    Serializer for DeviceUser model.
    Includes a computed field to check if the user has an active subscription.
    """
    has_active_subscription = serializers.SerializerMethodField()
    
    class Meta:
        model = DeviceUser
        fields = [
            'id',
            'device_id',
            'created_at',
            'last_active',
            'is_blocked',
            'has_active_subscription'
        ]
        read_only_fields = ['id', 'created_at', 'last_active']

    def get_has_active_subscription(self, obj):
        """Returns True if the user has an active subscription."""
        return obj.has_active_subscription()


# ======================================================================
# 2. RegisterDevice Serializer
# ======================================================================
class RegisterDeviceSerializer(serializers.Serializer):
    """
    Serializer to register or retrieve a device user.
    Checks if a user exists for a device_id; if not, creates one.
    """
    device_id = serializers.CharField(max_length=255, required=True)

    def validate_device_id(self, value):
        """Ensure the device_id is not empty."""
        if not value.strip():
            raise serializers.ValidationError("device_id cannot be empty")
        return value.strip()

    def create(self, validated_data):
        """
        Creates or retrieves a DeviceUser.
        Adds initial credits (10) if a new user.
        Updates last_active if user exists.
        """
        device_id = validated_data['device_id']
        user, created = DeviceUser.objects.get_or_create(device_id=device_id)

        if created:
            # Give 10 free credits to new users
            DeviceCredit.objects.create(user=user, credits=10)
        else:
            # Update last_active timestamp for returning users
            user.last_active = timezone.now()
            user.save()

        return user


# ======================================================================
# 3. DeviceCredit Serializer
# ======================================================================
class DeviceCreditSerializer(serializers.ModelSerializer):
    """Serializer for a user's credit wallet."""
    device_id = serializers.CharField(source='user.device_id', read_only=True)
    
    class Meta:
        model = DeviceCredit
        fields = ['id', 'device_id', 'credits', 'updated_at']
        read_only_fields = ['id', 'updated_at']


# ======================================================================
# 4. SubscriptionPlan Serializer
# ======================================================================
class SubscriptionPlanSerializer(serializers.ModelSerializer):
    """Serializer for subscription plans."""
    
    class Meta:
        model = SubscriptionPlan
        fields = [
            'id',
            'name',
            'price',
            'duration_days',
            'description',
            'created_at'
        ]
        read_only_fields = ['id', 'created_at']


# ======================================================================
# 5. DeviceSubscription Serializer
# ======================================================================
class DeviceSubscriptionSerializer(serializers.ModelSerializer):
    """
    Serializer for user subscriptions.
    Allows viewing plan details and creating a new subscription.
    """
    plan_details = SubscriptionPlanSerializer(source='plan', read_only=True)
    plan_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = DeviceSubscription
        fields = [
            'id',
            'plan_id',
            'plan_details',
            'start_date',
            'end_date',
            'is_active',
            'platform_transaction_id'
        ]
        read_only_fields = ['id', 'start_date', 'end_date']

    def validate_plan_id(self, value):
        """Ensure the plan exists."""
        if not SubscriptionPlan.objects.filter(id=value).exists():
            raise serializers.ValidationError("Invalid subscription plan")
        return value

    def create(self, validated_data):
        """
        Creates a new subscription for the user.
        Deactivates old active subscriptions.
        Adds subscription bonus credits.
        """
        user = validated_data['user']
        plan_id = validated_data.pop('plan_id')
        plan = SubscriptionPlan.objects.get(id=plan_id)

        # Deactivate old subscriptions
        DeviceSubscription.objects.filter(user=user, is_active=True).update(is_active=False)

        # Create new subscription
        subscription = DeviceSubscription.objects.create(user=user, plan=plan, **validated_data)

        # Add bonus credits (optional)
        try:
            credit_balance = user.credit_balance
            credit_balance.add_credits(50, reason='SUBSCRIPTION')
        except DeviceCredit.DoesNotExist:
            DeviceCredit.objects.create(user=user, credits=50)

        return subscription


# ======================================================================
# 6. DailyCreditClaim Serializer
# ======================================================================
class DailyCreditClaimSerializer(serializers.ModelSerializer):
    """
    Serializer for daily credit claims.
    Ensures users can only claim once per day.
    """
    class Meta:
        model = DailyCreditClaim
        fields = ['id', 'user', 'date', 'credits_given']
        read_only_fields = ['id', 'date']


# ======================================================================
# 7. CreditTransaction Serializer
# ======================================================================
class CreditTransactionSerializer(serializers.ModelSerializer):
    """
    Serializer for credit transactions.
    Shows reason and human-readable reason label.
    """
    reason_display = serializers.CharField(source='get_reason_display', read_only=True)

    class Meta:
        model = CreditTransaction
        fields = ['id', 'amount', 'reason', 'reason_display', 'created_at']
        read_only_fields = ['id', 'created_at']


# ======================================================================
# 8. ImageEnhancementJob Serializer
# ======================================================================
class ImageEnhancementJobSerializer(serializers.ModelSerializer):
    """
    Serializer for AI image enhancement jobs.
    Checks if user has enough credits before creating a job.
    """
    enhancement_type_display = serializers.CharField(source='get_enhancement_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = ImageEnhancementJob
        fields = [
            'id',
            'input_image',
            'output_image',
            'enhancement_type',
            'enhancement_type_display',
            'status',
            'status_display',
            'credit_used',
            'created_at',
            'completed_at'
        ]
        read_only_fields = ['id', 'output_image', 'status', 'completed_at']

    def validate(self, data):
        """
        Ensure the user has enough credits to perform the image enhancement.
        """
        user = self.context['request'].user
        credit_used = data.get('credit_used', 1)

        try:
            credit_balance = user.credit_balance
            if credit_balance.credits < credit_used:
                raise serializers.ValidationError(
                    "Insufficient credits. Please purchase more credits or subscribe."
                )
        except DeviceCredit.DoesNotExist:
            raise serializers.ValidationError("Credit balance not found")

        return data

    def create(self, validated_data):
        """
        Deduct credits and create an image enhancement job.
        """
        user = validated_data['user']
        credit_used = validated_data.get('credit_used', 1)

        # Deduct credits
        credit_balance = user.credit_balance
        credit_balance.deduct_credits(credit_used, reason='IMAGE_ENHANCE')

        # Create the job
        job = ImageEnhancementJob.objects.create(**validated_data)
        return job
