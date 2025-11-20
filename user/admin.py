from django.contrib import admin
from .models import (
    DeviceUser,
    DeviceCredit,
    SubscriptionPlan,
    DeviceSubscription,
    DailyCreditClaim,
    CreditTransaction,
    ImageEnhancementJob
)


@admin.register(DeviceUser)
class DeviceUserAdmin(admin.ModelAdmin):
    list_display = ['id', 'device_id', 'created_at', 'last_active', 'is_blocked']
    list_filter = ['is_blocked', 'created_at']
    search_fields = ['device_id']
    readonly_fields = ['created_at', 'last_active']
    ordering = ['-created_at']


@admin.register(DeviceCredit)
class DeviceCreditAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'credits', 'updated_at']
    search_fields = ['user__device_id']
    readonly_fields = ['updated_at']
    ordering = ['-updated_at']


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'price', 'duration_days', 'created_at']
    list_filter = ['created_at']
    search_fields = ['name']
    ordering = ['price']


@admin.register(DeviceSubscription)
class DeviceSubscriptionAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'plan', 'start_date', 'end_date', 'is_active']
    list_filter = ['is_active', 'start_date', 'plan']
    search_fields = ['user__device_id', 'platform_transaction_id']
    readonly_fields = ['start_date']
    ordering = ['-start_date']


@admin.register(DailyCreditClaim)
class DailyCreditClaimAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'date', 'credits_given']
    list_filter = ['date']
    search_fields = ['user__device_id']
    ordering = ['-date']


@admin.register(CreditTransaction)
class CreditTransactionAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'amount', 'reason', 'created_at']
    list_filter = ['reason', 'created_at']
    search_fields = ['user__device_id']
    readonly_fields = ['created_at']
    ordering = ['-created_at']


@admin.register(ImageEnhancementJob)
class ImageEnhancementJobAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'enhancement_type', 'status', 'credit_used', 'created_at']
    list_filter = ['enhancement_type', 'status', 'created_at']
    search_fields = ['user__device_id']
    readonly_fields = ['created_at', 'completed_at']
    ordering = ['-created_at']
