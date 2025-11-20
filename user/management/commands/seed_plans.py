from django.core.management.base import BaseCommand
from user.models import SubscriptionPlan


class Command(BaseCommand):
    help = 'Seed the database with initial subscription plans'

    def handle(self, *args, **options):
        """Create default subscription plans"""
        
        plans = [
            {
                'name': 'Weekly Pro',
                'price': 9.99,
                'duration_days': 7,
                'description': 'Weekly unlimited image enhancements with all AI models'
            },
            {
                'name': 'Monthly Pro',
                'price': 29.99,
                'duration_days': 30,
                'description': 'Monthly unlimited image enhancements with all AI models'
            },
            {
                'name': 'Yearly Pro',
                'price': 99.99,
                'duration_days': 365,
                'description': 'Yearly unlimited image enhancements with all AI models - Best Value!'
            },
        ]
        
        created_count = 0
        for plan_data in plans:
            plan, created = SubscriptionPlan.objects.get_or_create(
                name=plan_data['name'],
                defaults=plan_data
            )
            if created:
                created_count += 1
                self.stdout.write(
                    self.style.SUCCESS(f'✓ Created plan: {plan.name} - ${plan.price}')
                )
            else:
                self.stdout.write(
                    self.style.WARNING(f'⚠ Plan already exists: {plan.name}')
                )
        
        if created_count > 0:
            self.stdout.write(
                self.style.SUCCESS(f'\n🎉 Successfully created {created_count} subscription plan(s)!')
            )
        else:
            self.stdout.write(
                self.style.WARNING('\nℹ All plans already exist in the database.')
            )

