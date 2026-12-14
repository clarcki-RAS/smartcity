from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0005_rename_civil_signalement_user_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='signalement',
            name='category',
            field=models.CharField(choices=[('VOIRIE', 'Voirie'), ('ECLAIRAGE', 'Éclairage public'), ('DECHETS', 'Déchets / Propreté'), ('SECURITE', 'Sécurité'), ('EAU', 'Eau / Assainissement'), ('AUTRE', 'Autre')], default='AUTRE', max_length=32),
        ),
        migrations.AddField(
            model_name='signalement',
            name='category_confidence',
            field=models.FloatField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='signalement',
            name='category_needs_review',
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name='signalement',
            name='category_source',
            field=models.CharField(choices=[('ML', 'ml'), ('FALLBACK', 'fallback'), ('MANUAL', 'manual')], default='FALLBACK', max_length=16),
        ),
        migrations.AddField(
            model_name='mlmodel',
            name='is_active',
            field=models.BooleanField(default=False),
        ),
        migrations.AlterField(
            model_name='mlmodel',
            name='labels',
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name='mlmodel',
            name='precision',
            field=models.FloatField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name='mlmodel',
            name='version',
            field=models.CharField(blank=True, max_length=100, null=True),
        ),
        migrations.AddField(
            model_name='prediction',
            name='error',
            field=models.CharField(blank=True, default='', max_length=255),
        ),
        migrations.AddField(
            model_name='prediction',
            name='image',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='predictions', to='api.image'),
        ),
        migrations.AddField(
            model_name='prediction',
            name='needs_review',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='prediction',
            name='raw_label',
            field=models.CharField(blank=True, max_length=255, null=True),
        ),
        migrations.AlterField(
            model_name='prediction',
            name='confidence',
            field=models.FloatField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name='prediction',
            name='model',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to='api.mlmodel'),
        ),
    ]
