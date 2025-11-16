from celery import Celery
import os
from database import REDIS_URL

# Create Celery app
celery_app = Celery(
    "kyc_worker",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=['celery_tasks']
)

# Configure Celery
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=20 * 60,  # 20 minutes
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
)

# Define Celery tasks
@celery_app.task(bind=True)
def process_document_task(self, document_id: str, file_path: str):
    """
    Celery task for processing documents
    """
    try:
        # Update task status
        self.update_state(state='PROGRESS', meta={'status': 'Processing document...'})

        # Import here to avoid circular imports
        from kyc_service import KYCService

        kyc_service = KYCService()
        result = kyc_service.process_document_sync(document_id, file_path)

        if result.get('success'):
            return {
                'status': 'completed',
                'result': result
            }
        else:
            return {
                'status': 'failed',
                'error': result.get('error', 'Unknown error')
            }

    except Exception as e:
        self.update_state(
            state='FAILURE',
            meta={'error': str(e)}
        )
        raise

@celery_app.task(bind=True)
def assess_risk_task(self, application_id: str):
    """
    Celery task for risk assessment
    """
    try:
        self.update_state(state='PROGRESS', meta={'status': 'Assessing risk...'})

        from kyc_service import KYCService

        kyc_service = KYCService()
        result = kyc_service.assess_risk(application_id)

        return {
            'status': 'completed',
            'result': result
        }

    except Exception as e:
        self.update_state(
            state='FAILURE',
            meta={'error': str(e)}
        )
        raise

if __name__ == '__main__':
    celery_app.start()