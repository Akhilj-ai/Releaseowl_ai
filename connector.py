#task-14
#task-15
#task-23
#task-24

from config import get_external_api_token, get_external_api_url
from logger import get_logger
from mock_api import MockHTTPError, get_mock_page, get_mock_page_with_failure

logger = get_logger("connector")


def get_connector_config(api_url=None, api_token=None):
    resolved_url = api_url or get_external_api_url()
    resolved_token = api_token if api_token is not None else get_external_api_token()
    return {
        "api_url": resolved_url,
        "headers": {"Authorization": f"Bearer {resolved_token}"} if resolved_token else {},
    }


def fetch_all_records(api_url=None, api_token=None):
    cfg = get_connector_config(api_url=api_url, api_token=api_token)
    logger.info(
        "Starting paginated fetch from external API url=%s auth_configured=%s",
        cfg["api_url"],
        bool(cfg["headers"]),
    )

    all_records = []
    first_page = get_mock_page(1)

    if first_page is None:
        logger.warning("External API returned empty first page from url=%s", cfg["api_url"])
        return all_records

    total_pages = first_page["total_pages"]

    for page_number in range(1, total_pages + 1):
        response = get_mock_page(page_number)
        if response is None:
            continue
        all_records.extend(response["records"])

    logger.info("Fetched %d records across %d pages", len(all_records), total_pages)
    return all_records


#task-15
def fetch_page_with_retry(page, failure=None, max_retries=3, api_url=None, api_token=None):
    cfg = get_connector_config(api_url=api_url, api_token=api_token)
    for attempt in range(max_retries + 1):
        try:
            return get_mock_page_with_failure(page, failure)
        except MockHTTPError as error:
            if error.status_code == 401:
                logger.error(
                    "Connector auth failure (HTTP 401, not retrying) url=%s page=%s",
                    cfg["api_url"],
                    page,
                )
                raise
            if error.status_code not in [429, 500]:
                logger.error(
                    "Connector non-retryable HTTP %s url=%s page=%s",
                    error.status_code,
                    cfg["api_url"],
                    page,
                )
                raise
            logger.warning(
                "Connector transient HTTP %s url=%s page=%s attempt=%d/%d",
                error.status_code,
                cfg["api_url"],
                page,
                attempt + 1,
                max_retries + 1,
            )
            if attempt == max_retries:
                logger.error(
                    "Connector exhausted retries after HTTP %s url=%s page=%s",
                    error.status_code,
                    cfg["api_url"],
                    page,
                )
                raise
        except TimeoutError:
            logger.warning(
                "Connector timeout url=%s page=%s attempt=%d/%d",
                cfg["api_url"],
                page,
                attempt + 1,
                max_retries + 1,
            )
            if attempt == max_retries:
                logger.error(
                    "Connector exhausted retries after timeout url=%s page=%s",
                    cfg["api_url"],
                    page,
                )
                raise
