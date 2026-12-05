from app import pipeline
from app.workers.celery_app import app


@app.task(bind=True, max_retries=3, default_retry_delay=120)
def ingest_source(self, code: str):
    try:
        return pipeline.run_source(code)
    except Exception as e:  # network / provider errors → retry with delay
        raise self.retry(exc=e)


@app.task
def quality():
    return pipeline.run_quality()
