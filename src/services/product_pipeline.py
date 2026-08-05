from __future__ import annotations

from src.agent.orchestrator import WarrantyAgent
from src.rag.pipeline import GovernedRAG
from src.schemas import ClaimIntake, FinalResponse


class ProductPipeline:
    def __init__(self, rag: GovernedRAG, agent: WarrantyAgent):
        self.rag = rag
        self.agent = agent

    def run(self, claim: ClaimIntake) -> FinalResponse:
        query = f"{claim.issue_description} {claim.issue_category} warranty evidence exclusions"
        retrieval = self.rag.retrieve(query)
        return self.agent.run(claim, retrieval)
