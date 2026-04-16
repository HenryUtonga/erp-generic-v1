from django.db import migrations

def forwards(apps, schema_editor):
    Group = apps.get_model("auth", "Group")

    # Create groups (idempotent)
    for name in ["ER_PRICING_CREATOR", "ER_PRICING_ENDORSER", "ER_PRICING_APPROVER"]:
        Group.objects.get_or_create(name=name)

def backwards(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(name__in=[
        "ER_PRICING_CREATOR", "ER_PRICING_ENDORSER", "ER_PRICING_APPROVER"
    ]).delete()

class Migration(migrations.Migration):

    dependencies = [
        ("er_pricing", "0001_initial"),  # if this is different, Django will complain and we will fix in the next step
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
