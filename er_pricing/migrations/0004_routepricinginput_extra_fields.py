from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [
        ("er_pricing", "0003_excelformula"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.AddField(
                    model_name="routepricinginput",
                    name="s23_tpl",
                    field=models.DecimalField(max_digits=18, decimal_places=6, null=True, blank=True),
                ),
                migrations.AddField(
                    model_name="routepricinginput",
                    name="s24_usd_tonne",
                    field=models.DecimalField(max_digits=18, decimal_places=6, null=True, blank=True),
                ),
                migrations.AddField(
                    model_name="routepricinginput",
                    name="aa30_usd_m3",
                    field=models.DecimalField(max_digits=18, decimal_places=6, null=True, blank=True),
                ),
                migrations.AddField(
                    model_name="routepricinginput",
                    name="aa41_tpl",
                    field=models.DecimalField(max_digits=18, decimal_places=6, null=True, blank=True),
                ),
                migrations.AddField(
                    model_name="routepricinginput",
                    name="aa42_tpl",
                    field=models.DecimalField(max_digits=18, decimal_places=6, null=True, blank=True),
                ),
                migrations.AddField(
                    model_name="routepricinginput",
                    name="z28_pct",
                    field=models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True),
                ),
            ],
        )
    ]
