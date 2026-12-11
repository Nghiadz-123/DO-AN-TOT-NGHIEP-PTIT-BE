from .models import CVAnalysis


def candidate_analyses(candidate):
    return CVAnalysis.objects.filter(cv__candidate=candidate, cv__deleted_at__isnull=True).order_by('-updated_at')
