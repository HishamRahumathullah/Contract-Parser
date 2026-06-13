import meilisearch
from typing import List, Dict, Optional
from app.core.config import settings

class SearchService:
    def __init__(self, host: str = settings.MEILI_HOST, api_key: str = settings.MEILI_MASTER_KEY):
        self.client = meilisearch.Client(host, api_key)
        self.index = self.client.index('clauses')
        self._setup_index()

    def _setup_index(self):
        self.index.update_settings({
            'searchableAttributes': ['text_content', 'clause_type', 'contract_name'],
            'filterableAttributes': ['clause_type', 'risk_level', 'contract_id', 'org_id'],
            'sortableAttributes': ['created_at', 'confidence_score'],
            'rankingRules': [
                'words', 'typo', 'proximity', 'attribute', 'sort', 'exactness'
            ],
            'typoTolerance': {
                'enabled': True,
                'minWordSizeForTypos': {'oneTypo': 4, 'twoTypos': 8}
            }
        })

    def index_clause(self, clause: Dict):
        self.index.add_documents([clause])

    def search(self, query: str, filters: Optional[Dict] = None, limit: int = 50) -> Dict:
        search_params = {'limit': limit}
        if filters:
            filter_str = ' AND '.join([f"{k} = '{v}'" for k, v in filters.items()])
            search_params['filter'] = filter_str
        return self.index.search(query, search_params)
