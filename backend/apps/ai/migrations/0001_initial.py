import django.db.models.deletion
import django.utils.timezone
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('cvs', '0002_cv_parse_fields'),
        ('jobs', '0002_job_level_all_industries'),
    ]

    operations = [
        migrations.CreateModel(
            name='CVEmbedding',
            fields=[
                ('cv', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, primary_key=True, related_name='+', serialize=False, to='cvs.cv')),
                ('content_hash', models.CharField(max_length=64, verbose_name='SHA-256 văn bản đã embedding')),
                ('model', models.CharField(max_length=100, verbose_name='model embedding')),
                ('vector', models.JSONField(verbose_name='vector')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='ngày cập nhật')),
            ],
            options={
                'verbose_name': 'vector CV',
                'verbose_name_plural': 'vector CV',
                'db_table': 'cv_embeddings',
            },
        ),
        migrations.CreateModel(
            name='JobEmbedding',
            fields=[
                ('job', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, primary_key=True, related_name='+', serialize=False, to='jobs.job')),
                ('content_hash', models.CharField(max_length=64, verbose_name='SHA-256 văn bản đã embedding')),
                ('model', models.CharField(max_length=100, verbose_name='model embedding')),
                ('vector', models.JSONField(verbose_name='vector')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='ngày cập nhật')),
            ],
            options={
                'verbose_name': 'vector tin tuyển dụng',
                'verbose_name_plural': 'vector tin tuyển dụng',
                'db_table': 'job_embeddings',
            },
        ),
        migrations.CreateModel(
            name='CVAnalysis',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now, editable=False, verbose_name='ngày tạo')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='ngày cập nhật')),
                ('source_hash', models.CharField(blank=True, max_length=64, verbose_name='SHA-256 văn bản CV đã bóc tách')),
                ('profile', models.JSONField(blank=True, null=True, verbose_name='hồ sơ cấu trúc')),
                ('profiled_at', models.DateTimeField(blank=True, null=True, verbose_name='bóc tách lúc')),
                ('score_total', models.PositiveSmallIntegerField(blank=True, null=True, verbose_name='điểm CV')),
                ('score_breakdown', models.JSONField(blank=True, default=dict, verbose_name='điểm theo tiêu chí')),
                ('strengths', models.JSONField(blank=True, default=list, verbose_name='điểm mạnh')),
                ('weaknesses', models.JSONField(blank=True, default=list, verbose_name='điểm cần cải thiện')),
                ('scored_at', models.DateTimeField(blank=True, null=True, verbose_name='chấm điểm lúc')),
                ('suggestions', models.JSONField(blank=True, default=list, verbose_name='gợi ý sửa CV')),
                ('missing_keywords', models.JSONField(blank=True, default=list, verbose_name='từ khóa nên bổ sung')),
                ('reference_jobs', models.JSONField(blank=True, default=list, verbose_name='tin tham chiếu')),
                ('suggested_at', models.DateTimeField(blank=True, null=True, verbose_name='gợi ý lúc')),
                ('cv', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='+', to='cvs.cv', verbose_name='CV')),
                ('target_job', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='jobs.job', verbose_name='tin mục tiêu')),
            ],
            options={
                'verbose_name': 'phân tích CV',
                'verbose_name_plural': 'phân tích CV',
                'db_table': 'cv_analyses',
                'constraints': [models.CheckConstraint(condition=models.Q(('score_total__lte', 100)), name='ck_cv_analyses_score_range')],
            },
        ),
        migrations.CreateModel(
            name='JobMatch',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now, editable=False, verbose_name='ngày tạo')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='ngày cập nhật')),
                ('score', models.PositiveSmallIntegerField(verbose_name='điểm AI')),
                ('matched_skills', models.JSONField(blank=True, default=list, verbose_name='kỹ năng phù hợp')),
                ('missing_skills', models.JSONField(blank=True, default=list, verbose_name='kỹ năng còn thiếu')),
                ('reason', models.TextField(blank=True, verbose_name='nhận xét')),
                ('cv_hash', models.CharField(max_length=64, verbose_name='SHA-256 văn bản CV')),
                ('job_hash', models.CharField(max_length=64, verbose_name='SHA-256 nội dung tin')),
                ('cv', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+', to='cvs.cv', verbose_name='CV')),
                ('job', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+', to='jobs.job', verbose_name='tin tuyển dụng')),
            ],
            options={
                'verbose_name': 'AI đánh giá CV - tin',
                'verbose_name_plural': 'AI đánh giá CV - tin',
                'db_table': 'match_results',
                'constraints': [models.UniqueConstraint(fields=('cv', 'job'), name='uq_match_results_cv_job'), models.CheckConstraint(condition=models.Q(('score__lte', 100)), name='ck_match_results_score_range')],
            },
        ),
    ]
