import django.db.models.deletion
import django.utils.timezone
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('applications', '0001_initial'),
        ('candidates', '0002_job_level_all_industries'),
        ('jobs', '0002_job_level_all_industries'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Invitation',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now, editable=False, verbose_name='ngày tạo')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='ngày cập nhật')),
                ('message', models.TextField(verbose_name='nội dung thư mời')),
                ('status', models.CharField(choices=[('pending', 'Chờ phản hồi'), ('accepted', 'Đã ứng tuyển'), ('declined', 'Đã từ chối')], default='pending', max_length=20, verbose_name='trạng thái')),
                ('read_at', models.DateTimeField(blank=True, null=True, verbose_name='ứng viên đã xem lúc')),
                ('responded_at', models.DateTimeField(blank=True, null=True, verbose_name='phản hồi lúc')),
                ('application', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='applications.application', verbose_name='hồ sơ đã nộp')),
                ('candidate', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+', to='candidates.candidateprofile', verbose_name='ứng viên')),
                ('job', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+', to='jobs.job', verbose_name='tin tuyển dụng')),
                ('sender', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL, verbose_name='người gửi')),
            ],
            options={
                'verbose_name': 'thư mời ứng tuyển',
                'verbose_name_plural': 'thư mời ứng tuyển',
                'db_table': 'invitations',
                'ordering': ['-created_at'],
                'indexes': [models.Index(fields=['candidate', '-created_at'], name='idx_invitations_candidate')],
                'constraints': [models.UniqueConstraint(fields=('job', 'candidate'), name='uq_invitations_job_candidate'), models.CheckConstraint(condition=models.Q(('status__in', ['pending', 'accepted', 'declined'])), name='ck_invitations_status')],
            },
        ),
    ]
