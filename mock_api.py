#task-14

mock_pages = {
    1:{
        "page":1,
        "total_pages": 3,
        "records":[
            {"id": "SF01", "source": "Salesforce"},
            {"id": "SF02", "source": "Salesforce"}
        ]
    },
    2:{
        "page":2,
        "total_pages":3,
        "records":[
            {"id": "J01", "source": "Jira"},
            {"id": "J02", "source": "Jira"}
        ]
    },
    3:{
        "page":3,
        "total_pages":3,
        "records":[
            {"id": "SN01", "source": "ServiceNow"},
            {"id": "SN02", "source": "ServiceNow"}
        ]
    }
}

def get_mock_page(page):
    return mock_pages.get(page)


#task-15

class MockHTTPError(Exception):

    def __init__(self, status_code):
        self.status_code = status_code
        super().__init__(f"HTTP Error: {status_code}")

def get_mock_page_with_failure(page, failure = None):

    if failure == "timeout":
        raise TimeoutError("API request timed out")
    
    elif failure == 401:
        raise MockHTTPError(401)
    
    elif failure == 429:
        raise MockHTTPError(429)
    
    elif failure == 500:
        raise MockHTTPError(500)
    
    return get_mock_page(page)