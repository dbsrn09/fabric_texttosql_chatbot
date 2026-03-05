"""의도 분류 - 본 앱은 data_query만 사용"""


def classify_query_intent(llm_caller, query):
    """항상 data_query (SQL 조회)"""
    return 'data_query'


def check_context_needed(llm_caller, query, conversation_history):
    if not conversation_history:
        return False
    context_keywords = ['그', '그거', '저거', '이거', '그것', '이것', '저것', '해당', '위에', '앞에서', '방금', '아까']
    return any(kw in query for kw in context_keywords)
