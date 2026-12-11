from ..models import CVEmbedding, JobEmbedding
from . import embeddings


def cv_vector(cv, profile: dict) -> list[float]:
    text = embeddings.cv_text(profile)
    digest = embeddings.content_hash(text)
    stored = CVEmbedding.objects.filter(cv=cv).first()
    if stored and stored.content_hash == digest and stored.model == embeddings.current_model():
        return stored.vector
    (vector,), model = embeddings.embed_texts([text])
    CVEmbedding.objects.update_or_create(cv=cv, defaults={'content_hash': digest, 'model': model, 'vector': vector})
    return vector


def job_vectors(jobs) -> dict:
    return sync_jobs(jobs)[0]


def sync_jobs(jobs) -> tuple[dict, int]:
    texts = {job.pk: embeddings.job_text(job) for job in jobs}
    if not texts:
        return {}, 0
    digests = {pk: embeddings.content_hash(text) for pk, text in texts.items()}
    model = embeddings.current_model()
    vectors = {
        stored.job_id: stored.vector
        for stored in JobEmbedding.objects.filter(job_id__in=texts, model=model)
        if stored.content_hash == digests[stored.job_id]
    }
    missing = [pk for pk in texts if pk not in vectors]
    if missing:
        new_vectors, model = embeddings.embed_texts([texts[pk] for pk in missing])
        JobEmbedding.objects.bulk_create(
            [
                JobEmbedding(job_id=pk, content_hash=digests[pk], model=model, vector=vector)
                for pk, vector in zip(missing, new_vectors)
            ],
            update_conflicts=True,
            unique_fields=['job'],
            update_fields=['content_hash', 'model', 'vector', 'updated_at'],
        )
        vectors.update(zip(missing, new_vectors))
    return vectors, len(missing)
