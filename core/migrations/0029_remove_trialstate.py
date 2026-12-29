from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0028_transfer_rate_base_endpoint_scope"),
    ]

    operations = [
        migrations.DeleteModel(name="TrialState"),
    ]
