from django.db import migrations


def create_memberships(apps, schema_editor):
    """Owners become 'owner', professionals 'staff'. Someone in two businesses stops the migration:
    a person belongs to one business, and picking one silently could lock them out of the other."""
    Business = apps.get_model('businesses', 'Business')
    Professional = apps.get_model('businesses', 'Professional')
    Membership = apps.get_model('businesses', 'Membership')

    places = {}
    for business in Business.objects.all():
        places.setdefault(business.owner_id, set()).add(business.pk)
    # A deactivated professional has no access, so they don't hold a place in that business
    active = Professional.objects.filter(is_active=True)
    for professional in active:
        places.setdefault(professional.user_id, set()).add(professional.business_id)
    in_two = sorted(user for user, businesses in places.items() if len(businesses) > 1)
    if in_two:
        raise RuntimeError(
            f'These user ids belong to more than one business: {in_two}. '
            'Leave each person in one business, then run migrate again.'
        )

    for business in Business.objects.all():
        Membership.objects.get_or_create(
            user_id=business.owner_id, defaults={'business': business, 'role': 'owner'}
        )
    for professional in active:
        Membership.objects.get_or_create(
            user_id=professional.user_id,
            defaults={'business_id': professional.business_id, 'role': 'staff'},
        )


def remove_memberships(apps, schema_editor):
    apps.get_model('businesses', 'Membership').objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [('businesses', '0006_membership')]

    operations = [migrations.RunPython(create_memberships, remove_memberships)]
