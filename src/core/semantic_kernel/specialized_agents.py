# Specialized SK Agents
"""Specialized banking agents using Semantic Kernel"""
from typing import Optional, Dict, Any
from semantic_kernel import Kernel
import logging

from .sk_agent import SKAgent
from .plugins import (
    AccountPlugin,
    TransactionPlugin,
    LoanPlugin,
    FraudDetectionPlugin,
    DocumentRetrievalPlugin
)

logger = logging.getLogger(__name__)


class SKAccountAgent(SKAgent):
    """Account services agent using SK"""
    
    def __init__(self, kernel: Optional[Kernel] = None):
        super().__init__(
            agent_id="sk_account_001",
            name="Account Services Agent",
            description="Handles account balance, statements, and account information queries",
            kernel=kernel,
            plugins=[AccountPlugin(), TransactionPlugin()]
        )


class SKLoanAgent(SKAgent):
    """Loan services agent using SK"""
    
    def __init__(self, kernel: Optional[Kernel] = None):
        super().__init__(
            agent_id="sk_loan_001",
            name="Loan Services Agent",
            description="Handles loan applications, eligibility checks, and interest rate queries",
            kernel=kernel,
            plugins=[LoanPlugin()]
        )


class SKFraudAgent(SKAgent):
    """Fraud detection agent using SK"""
    
    def __init__(self, kernel: Optional[Kernel] = None):
        super().__init__(
            agent_id="sk_fraud_001",
            name="Fraud Detection Agent",
            description="Analyzes transactions for fraud risk and monitors suspicious activity",
            kernel=kernel,
            plugins=[FraudDetectionPlugin()]
        )


class SKDocumentAgent(SKAgent):
    """Document retrieval agent using SK with RAG"""
    
    def __init__(self, kernel: Optional[Kernel] = None):
        super().__init__(
            agent_id="sk_document_001",
            name="Document Retrieval Agent",
            description="Retrieves and provides information from banking documents, policies, and FAQs",
            kernel=kernel,
            plugins=[DocumentRetrievalPlugin()]
        )
    
    async def retrieve_and_answer(self, query: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Retrieve documents and generate answer using RAG"""
        # First retrieve relevant documents
        search_result = await self.kernel.invoke_function(
            plugin_name="documentretrieval",
            function_name="search_banking_documents",
            query=query
        )
        
        # Build RAG prompt with retrieved documents
        rag_prompt = f"""
        Based on the following banking documents, answer the user's question.
        
        Retrieved Documents:
        {search_result}
        
        User Question: {query}
        
        Provide a clear, accurate answer based on the documents above.
        """
        
        return await self.process(rag_prompt, context)


class SKSupportAgent(SKAgent):
    """General support agent using SK"""
    
    def __init__(self, kernel: Optional[Kernel] = None):
        super().__init__(
            agent_id="sk_support_001",
            name="Customer Support Agent",
            description="Handles general customer support queries and provides assistance",
            kernel=kernel,
            plugins=[DocumentRetrievalPlugin(), AccountPlugin()]
        )
