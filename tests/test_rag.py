from src.rag.pipeline import GovernedRAG


def test_rag_indexes_knowledge_base():
    rag = GovernedRAG()
    assert rag.ingest() > 0
    result = rag.retrieve("ضمان الجهاز وإثبات الشراء")
    assert result.status in {"sufficient", "weak"}
    if result.chunks:
        assert result.sources[0].source_id
        assert result.sources[0].chunk_id


def test_rag_filters_scope_before_context():
    rag = GovernedRAG()
    rag.ingest()
    result = rag.retrieve("سياسة الضمان", tenant_id="UNAUTHORIZED-TENANT")
    assert result.status == "weak"
    assert result.chunks == []
