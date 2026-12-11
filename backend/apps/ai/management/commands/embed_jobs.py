from django.core.management.base import BaseCommand, CommandError

from apps.ai.llm.exceptions import AIError
from apps.ai.vectorstore import indexer
from apps.jobs import selectors


class Command(BaseCommand):
    help = 'Embedding các tin tuyển dụng đang tuyển chưa có vector hoặc có vector đã cũ.'

    def handle(self, *args, **options):
        jobs = list(selectors.public_jobs())
        try:
            _, embedded = indexer.sync_jobs(jobs)
        except AIError as exc:
            raise CommandError(str(exc.detail)) from exc
        self.stdout.write(self.style.SUCCESS(
            f'Hoàn tất: {len(jobs)} tin đang tuyển, {embedded} tin vừa embedding, {len(jobs) - embedded} tin đã có vector.'
        ))
