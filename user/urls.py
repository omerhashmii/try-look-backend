from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    DeviceUserViewSet,
    CreditViewSet,
    SubscriptionViewSet,
    ImageEnhancementJobViewSet
)

app_name = 'user'

router = DefaultRouter()
router.register(r'users', DeviceUserViewSet, basename='device-user')
router.register(r'credits', CreditViewSet, basename='credit')
router.register(r'subscription', SubscriptionViewSet, basename='subscription')
router.register(r'enhance', ImageEnhancementJobViewSet, basename='enhancement')

urlpatterns = [
    # Device User endpoints
    path('register/', DeviceUserViewSet.as_view({'post': 'register'}), name='register'),
    path('me/', DeviceUserViewSet.as_view({'get': 'me'}), name='me'),
    
    # Credit endpoints
    path('credits/', CreditViewSet.as_view({'get': 'get_credits'}), name='get-credits'),
    path('credits/claim/', CreditViewSet.as_view({'post': 'claim_daily'}), name='claim-daily'),
    
    # Subscription endpoints
    path('subscription/plans/', SubscriptionViewSet.as_view({'get': 'plans'}), name='subscription-plans'),
    path('subscription/subscribe/', SubscriptionViewSet.as_view({'post': 'subscribe'}), name='subscribe'),
    path('subscription/active/', SubscriptionViewSet.as_view({'get': 'active'}), name='active-subscription'),
    
    # Enhancement job endpoints
    path('enhance/', ImageEnhancementJobViewSet.as_view({
        'get': 'list',
        'post': 'create'
    }), name='enhance-list'),
    path('enhance/<int:pk>/', ImageEnhancementJobViewSet.as_view({
        'get': 'retrieve'
    }), name='enhance-detail'),
    
    # Include router URLs (for any additional endpoints)
    path('', include(router.urls)),
]

