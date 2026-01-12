# Investment agent
"""
Investment Agent - Handles investment accounts, portfolio management, and investment advice.
"""
from collections import defaultdict
import hashlib
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta, timezone
from enum import Enum
from decimal import Decimal
import random
import json

from pydantic import BaseModel

from agents.base.base_agent import (
    BaseAgent,
    AgentMessage,
    AgentResponse,
    AgentType,
    AgentCapability,
    AgentContext,
)
from agents.base.rag_agent import RAGAgent, RAGConfig
import logging

logger = logging.getLogger(__name__)


class InvestmentAccountType(Enum):
    """Investment account types."""

    BROKERAGE = "brokerage"
    IRA = "ira"  # Individual Retirement Account
    ROTH_IRA = "roth_ira"
    _401K = "401k"
    _529 = "529"  # Education savings
    CUSTODIAL = "custodial"
    TRUST = "trust"


class InvestmentRiskProfile(Enum):
    """Investment risk profiles."""

    CONSERVATIVE = "conservative"
    MODERATE = "moderate"
    BALANCED = "balanced"
    GROWTH = "growth"
    AGGRESSIVE = "aggressive"


class AssetClass(Enum):
    """Asset classes."""

    STOCKS = "stocks"
    BONDS = "bonds"
    ETFs = "etfs"
    MUTUAL_FUNDS = "mutual_funds"
    REAL_ESTATE = "real_estate"
    COMMODITIES = "commodities"
    CASH = "cash"
    CRYPTO = "crypto"
    ALTERNATIVES = "alternatives"


class TransactionAction(Enum):
    """Investment transaction actions."""

    BUY = "buy"
    SELL = "sell"
    DIVIDEND = "dividend"
    REINVEST = "reinvest"
    TRANSFER_IN = "transfer_in"
    TRANSFER_OUT = "transfer_out"
    FEE = "fee"


class Security(BaseModel):
    """Security model."""

    symbol: str
    name: str
    asset_class: AssetClass
    category: str
    expense_ratio: Decimal = Decimal("0.0")
    dividend_yield: Decimal = Decimal("0.0")
    risk_level: str = "medium"
    description: str = ""
    last_price: Decimal = Decimal("0.0")
    last_updated: datetime = datetime.now(timezone.utc)


class PortfolioAllocation(BaseModel):
    """Portfolio allocation model."""

    asset_class: AssetClass
    target_percentage: Decimal
    current_percentage: Decimal
    value: Decimal = Decimal("0.0")


class InvestmentAccount(BaseModel):
    """Investment account model."""

    account_id: str
    customer_id: str
    account_type: InvestmentAccountType
    account_number: str
    nickname: Optional[str] = None
    risk_profile: InvestmentRiskProfile = InvestmentRiskProfile.MODERATE
    current_value: Decimal = Decimal("0.0")
    cash_balance: Decimal = Decimal("0.0")
    invested_value: Decimal = Decimal("0.0")
    total_deposits: Decimal = Decimal("0.0")
    total_withdrawals: Decimal = Decimal("0.0")
    total_return: Decimal = Decimal("0.0")
    annual_return: Decimal = Decimal("0.0")
    status: str = "active"
    opened_date: datetime = datetime.now(timezone.utc)
    last_updated: datetime = datetime.now(timezone.utc)
    holdings: Dict[str, Decimal] = {}  # symbol -> quantity
    allocation: List[PortfolioAllocation] = []


class InvestmentTransaction(BaseModel):
    """Investment transaction model."""

    transaction_id: str
    account_id: str
    action: TransactionAction
    symbol: str
    quantity: Decimal
    price: Decimal
    amount: Decimal
    fees: Decimal = Decimal("0.0")
    net_amount: Decimal
    settlement_date: datetime
    status: str = "pending"
    reference: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime = datetime.now(timezone.utc)
    executed_at: Optional[datetime] = None


class InvestmentGoal(BaseModel):
    """Investment goal model."""

    goal_id: str
    account_id: str
    name: str
    target_amount: Decimal
    current_amount: Decimal = Decimal("0.0")
    target_date: datetime
    monthly_contribution: Decimal = Decimal("0.0")
    risk_profile: InvestmentRiskProfile = InvestmentRiskProfile.MODERATE
    progress_percentage: Decimal = Decimal("0.0")
    status: str = "active"
    created_at: datetime = datetime.now(timezone.utc)
    updated_at: datetime = datetime.now(timezone.utc)


class InvestmentAgent(RAGAgent):
    """
    Investment Agent for managing investment accounts and providing investment advice.

    Responsibilities:
    - Investment account management
    - Portfolio construction and rebalancing
    - Investment research and recommendations
    - Trade execution
    - Performance tracking and reporting
    - Goal-based investing
    - Risk assessment and management
    """

    def __init__(
        self,
        agent_id: str = "investment_agent_001",
        name: str = "Investment Advisor",
        description: str = "Manages investment accounts, provides investment advice, and executes trades",
        **kwargs,
    ):
        """
        Initialize Investment Agent.

        Args:
            agent_id: Agent identifier
            name: Agent name
            description: Agent description
        """
        # Configure RAG for investment research and regulations
        rag_config = RAGConfig(
            retrieval_top_k=5,
            similarity_threshold=0.75,
            max_context_length=4000,
            include_sources=True,
            rerank_results=True,
            hybrid_search=True,
            use_citations=True,
        )

        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.INVESTMENT,
            name=name,
            description=description,
            capabilities=[
                AgentCapability.DECISION_MAKING,
                AgentCapability.VALIDATION,
                AgentCapability.APPROVAL,
            ],
            rag_config=rag_config,
            knowledge_base_name="investment_research_regulations",
            **kwargs,
        )

        # Investment management
        self.investment_accounts: Dict[str, InvestmentAccount] = {}
        self.investment_transactions: Dict[str, List[InvestmentTransaction]] = defaultdict(list)
        self.investment_goals: Dict[str, InvestmentGoal] = {}

        # Securities database
        self.securities: Dict[str, Security] = {}

        # Portfolio models by risk profile
        self.portfolio_models = self._initialize_portfolio_models()

        # Investment strategies
        self.investment_strategies = self._initialize_investment_strategies()

        # Market data (simulated)
        self.market_data = self._initialize_market_data()

        # Initialize with sample data
        self._initialize_securities()
        self._initialize_sample_data()

    def _initialize_portfolio_models(self) -> Dict[str, List[PortfolioAllocation]]:
        """Initialize portfolio models by risk profile."""
        return {
            "conservative": [
                PortfolioAllocation(
                    asset_class=AssetClass.BONDS,
                    target_percentage=Decimal("0.60"),
                    current_percentage=Decimal("0.0"),
                ),
                PortfolioAllocation(
                    asset_class=AssetClass.STOCKS,
                    target_percentage=Decimal("0.30"),
                    current_percentage=Decimal("0.0"),
                ),
                PortfolioAllocation(
                    asset_class=AssetClass.CASH,
                    target_percentage=Decimal("0.10"),
                    current_percentage=Decimal("0.0"),
                ),
            ],
            "moderate": [
                PortfolioAllocation(
                    asset_class=AssetClass.STOCKS,
                    target_percentage=Decimal("0.50"),
                    current_percentage=Decimal("0.0"),
                ),
                PortfolioAllocation(
                    asset_class=AssetClass.BONDS,
                    target_percentage=Decimal("0.40"),
                    current_percentage=Decimal("0.0"),
                ),
                PortfolioAllocation(
                    asset_class=AssetClass.CASH,
                    target_percentage=Decimal("0.10"),
                    current_percentage=Decimal("0.0"),
                ),
            ],
            "balanced": [
                PortfolioAllocation(
                    asset_class=AssetClass.STOCKS,
                    target_percentage=Decimal("0.60"),
                    current_percentage=Decimal("0.0"),
                ),
                PortfolioAllocation(
                    asset_class=AssetClass.BONDS,
                    target_percentage=Decimal("0.30"),
                    current_percentage=Decimal("0.0"),
                ),
                PortfolioAllocation(
                    asset_class=AssetClass.REAL_ESTATE,
                    target_percentage=Decimal("0.10"),
                    current_percentage=Decimal("0.0"),
                ),
            ],
            "growth": [
                PortfolioAllocation(
                    asset_class=AssetClass.STOCKS,
                    target_percentage=Decimal("0.70"),
                    current_percentage=Decimal("0.0"),
                ),
                PortfolioAllocation(
                    asset_class=AssetClass.BONDS,
                    target_percentage=Decimal("0.20"),
                    current_percentage=Decimal("0.0"),
                ),
                PortfolioAllocation(
                    asset_class=AssetClass.REAL_ESTATE,
                    target_percentage=Decimal("0.10"),
                    current_percentage=Decimal("0.0"),
                ),
            ],
            "aggressive": [
                PortfolioAllocation(
                    asset_class=AssetClass.STOCKS,
                    target_percentage=Decimal("0.80"),
                    current_percentage=Decimal("0.0"),
                ),
                PortfolioAllocation(
                    asset_class=AssetClass.ETFs,
                    target_percentage=Decimal("0.15"),
                    current_percentage=Decimal("0.0"),
                ),
                PortfolioAllocation(
                    asset_class=AssetClass.CRYPTO,
                    target_percentage=Decimal("0.05"),
                    current_percentage=Decimal("0.0"),
                ),
            ],
        }

    def _initialize_investment_strategies(self) -> Dict[str, Dict[str, Any]]:
        """Initialize investment strategies."""
        return {
            "dollar_cost_averaging": {
                "description": "Invest fixed amount regularly regardless of market conditions",
                "benefits": [
                    "Reduces impact of volatility",
                    "Eliminates market timing",
                    "Builds discipline",
                ],
                "suitable_for": ["Long-term investors", "Retirement savings", "Education funds"],
            },
            "value_investing": {
                "description": "Invest in undervalued securities with strong fundamentals",
                "benefits": ["Focus on intrinsic value", "Margin of safety", "Long-term growth"],
                "suitable_for": [
                    "Patient investors",
                    "Fundamental analysts",
                    "Contrarian investors",
                ],
            },
            "growth_investing": {
                "description": "Invest in companies with above-average growth potential",
                "benefits": [
                    "High growth potential",
                    "Capital appreciation",
                    "Innovation exposure",
                ],
                "suitable_for": ["Risk-tolerant investors", "Tech enthusiasts", "Growth seekers"],
            },
            "income_investing": {
                "description": "Focus on generating regular income through dividends and interest",
                "benefits": ["Steady income stream", "Lower volatility", "Capital preservation"],
                "suitable_for": ["Retirees", "Income-focused investors", "Conservative investors"],
            },
            "index_investing": {
                "description": "Invest in broad market indexes to match market performance",
                "benefits": ["Low cost", "Diversification", "Consistent returns"],
                "suitable_for": [
                    "Passive investors",
                    "Cost-conscious investors",
                    "Long-term holders",
                ],
            },
        }

    def _initialize_market_data(self) -> Dict[str, Any]:
        """Initialize simulated market data."""
        return {
            "market_status": "open",
            "last_updated": datetime.now(timezone.utc).isoformat(),
            "indices": {
                "SPX": {
                    "price": Decimal("4500.50"),
                    "change": Decimal("0.85"),
                    "change_percent": Decimal("0.02"),
                },
                "DJI": {
                    "price": Decimal("35000.75"),
                    "change": Decimal("120.50"),
                    "change_percent": Decimal("0.35"),
                },
                "NDX": {
                    "price": Decimal("15000.25"),
                    "change": Decimal("45.75"),
                    "change_percent": Decimal("0.31"),
                },
            },
            "trend": "bullish",
            "volatility": "low",
        }

    def _initialize_securities(self):
        """Initialize securities database."""
        securities = [
            Security(
                symbol="VTI",
                name="Vanguard Total Stock Market ETF",
                asset_class=AssetClass.ETFs,
                category="US Total Market",
                expense_ratio=Decimal("0.0003"),
                dividend_yield=Decimal("0.014"),
                risk_level="medium",
                description="Provides exposure to the entire U.S. equity market",
                last_price=Decimal("225.50"),
            ),
            Security(
                symbol="BND",
                name="Vanguard Total Bond Market ETF",
                asset_class=AssetClass.BONDS,
                category="US Aggregate Bond",
                expense_ratio=Decimal("0.00035"),
                dividend_yield=Decimal("0.028"),
                risk_level="low",
                description="Provides broad exposure to U.S. investment-grade bonds",
                last_price=Decimal("78.25"),
            ),
            Security(
                symbol="VXUS",
                name="Vanguard Total International Stock ETF",
                asset_class=AssetClass.ETFs,
                category="International Equity",
                expense_ratio=Decimal("0.0008"),
                dividend_yield=Decimal("0.032"),
                risk_level="medium",
                description="Provides exposure to non-U.S. developed and emerging markets",
                last_price=Decimal("58.75"),
            ),
            Security(
                symbol="AAPL",
                name="Apple Inc.",
                asset_class=AssetClass.STOCKS,
                category="Technology",
                expense_ratio=Decimal("0.0"),
                dividend_yield=Decimal("0.005"),
                risk_level="medium",
                description="Multinational technology company",
                last_price=Decimal("175.25"),
            ),
            Security(
                symbol="MSFT",
                name="Microsoft Corporation",
                asset_class=AssetClass.STOCKS,
                category="Technology",
                expense_ratio=Decimal("0.0"),
                dividend_yield=Decimal("0.008"),
                risk_level="medium",
                description="Multinational technology corporation",
                last_price=Decimal("330.50"),
            ),
            Security(
                symbol="JPM",
                name="JPMorgan Chase & Co.",
                asset_class=AssetClass.STOCKS,
                category="Financials",
                expense_ratio=Decimal("0.0"),
                dividend_yield=Decimal("0.025"),
                risk_level="medium",
                description="Multinational investment bank and financial services",
                last_price=Decimal("145.75"),
            ),
        ]

        for security in securities:
            self.securities[security.symbol] = security

    def _initialize_sample_data(self):
        """Initialize sample investment data."""
        # Sample investment account
        sample_account = InvestmentAccount(
            account_id="INV001",
            customer_id="cust_001",
            account_type=InvestmentAccountType.BROKERAGE,
            account_number="INV123456789",
            nickname="Retirement Savings",
            risk_profile=InvestmentRiskProfile.MODERATE,
            current_value=Decimal("125000.00"),
            cash_balance=Decimal("10000.00"),
            invested_value=Decimal("115000.00"),
            total_deposits=Decimal("100000.00"),
            total_withdrawals=Decimal("0.00"),
            total_return=Decimal("25000.00"),
            annual_return=Decimal("0.08"),
            holdings={
                "VTI": Decimal("200.0"),  # 200 shares
                "BND": Decimal("500.0"),  # 500 shares
                "AAPL": Decimal("50.0"),  # 50 shares
            },
        )

        # Calculate allocation
        sample_account.allocation = self._calculate_portfolio_allocation(sample_account)

        self.investment_accounts["INV001"] = sample_account

        # Sample investment goal
        sample_goal = InvestmentGoal(
            goal_id="GOAL001",
            account_id="INV001",
            name="Retirement Fund",
            target_amount=Decimal("1000000.00"),
            current_amount=Decimal("125000.00"),
            target_date=datetime.now(timezone.utc) + timedelta(days=365 * 20),  # 20 years
            monthly_contribution=Decimal("1000.00"),
            risk_profile=InvestmentRiskProfile.MODERATE,
            progress_percentage=Decimal("0.125"),
        )

        self.investment_goals["GOAL001"] = sample_goal

    def _calculate_portfolio_allocation(
        self, account: InvestmentAccount
    ) -> List[PortfolioAllocation]:
        """Calculate current portfolio allocation."""
        # Get portfolio model for risk profile
        risk_profile = account.risk_profile.value
        if risk_profile not in self.portfolio_models:
            return []

        model = self.portfolio_models[risk_profile]

        # Calculate current values for each asset class
        total_invested = account.invested_value
        if total_invested == 0:
            return model

        # Initialize allocation with model targets
        allocation = []
        for allocation_item in model:
            # Find securities in this asset class
            class_value = Decimal("0.0")
            for symbol, quantity in account.holdings.items():
                if symbol in self.securities:
                    security = self.securities[symbol]
                    if security.asset_class == allocation_item.asset_class:
                        class_value += quantity * security.last_price

            current_percentage = (
                class_value / total_invested if total_invested > 0 else Decimal("0.0")
            )

            allocation.append(
                PortfolioAllocation(
                    asset_class=allocation_item.asset_class,
                    target_percentage=allocation_item.target_percentage,
                    current_percentage=current_percentage,
                    value=class_value,
                )
            )

        return allocation

    async def create_investment_account(
        self,
        customer_id: str,
        account_type: InvestmentAccountType,
        nickname: Optional[str] = None,
        risk_profile: InvestmentRiskProfile = InvestmentRiskProfile.MODERATE,
        initial_deposit: Decimal = Decimal("0.0"),
    ) -> Dict[str, Any]:
        """
        Create a new investment account.

        Args:
            customer_id: Customer identifier
            account_type: Type of investment account
            nickname: Account nickname
            risk_profile: Risk profile
            initial_deposit: Initial deposit amount

        Returns:
            Account creation result
        """
        # Generate account ID
        account_id = (
            f"INV{datetime.now(timezone.utc).strftime('%Y%m%d')}_{len(self.investment_accounts) + 1:04d}"
        )

        # Generate account number
        account_number = (
            f"INV{hashlib.md5(f'{customer_id}{account_id}'.encode()).hexdigest()[:12].upper()}"
        )

        # Create account
        account = InvestmentAccount(
            account_id=account_id,
            customer_id=customer_id,
            account_type=account_type,
            account_number=account_number,
            nickname=nickname,
            risk_profile=risk_profile,
            cash_balance=initial_deposit,
            current_value=initial_deposit,
        )

        # Set allocation based on risk profile
        risk_profile_str = risk_profile.value
        if risk_profile_str in self.portfolio_models:
            account.allocation = [
                PortfolioAllocation(
                    asset_class=item.asset_class,
                    target_percentage=item.target_percentage,
                    current_percentage=Decimal("0.0"),
                    value=Decimal("0.0"),
                )
                for item in self.portfolio_models[risk_profile_str]
            ]

        self.investment_accounts[account_id] = account

        # Record initial deposit if any
        if initial_deposit > 0:
            await self._record_transaction(
                account_id,
                TransactionAction.TRANSFER_IN,
                "CASH",
                1,
                initial_deposit,
                initial_deposit,
                "Initial deposit",
            )

        logger.info(f"Created investment account {account_id} for customer {customer_id}")

        return {
            "success": True,
            "account_id": account_id,
            "account_number": account_number,
            "account_type": account_type.value,
            "risk_profile": risk_profile.value,
            "initial_deposit": float(initial_deposit),
            "portfolio_model": [
                {
                    "asset_class": item.asset_class.value,
                    "target_percentage": float(item.target_percentage),
                }
                for item in account.allocation
            ],
            "next_steps": ["Fund account", "Set investment goals", "Review portfolio"],
        }

    async def _record_transaction(
        self,
        account_id: str,
        action: TransactionAction,
        symbol: str,
        quantity: Decimal,
        price: Decimal,
        amount: Decimal,
        notes: Optional[str] = None,
    ) -> str:
        """Record an investment transaction."""
        transaction_id = f"TRX{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"

        fees = Decimal("0.0")
        if action in [TransactionAction.BUY, TransactionAction.SELL]:
            fees = amount * Decimal("0.001")  # 0.1% transaction fee

        net_amount = amount - fees if action == TransactionAction.BUY else amount - fees

        transaction = InvestmentTransaction(
            transaction_id=transaction_id,
            account_id=account_id,
            action=action,
            symbol=symbol,
            quantity=quantity,
            price=price,
            amount=amount,
            fees=fees,
            net_amount=net_amount,
            settlement_date=datetime.now(timezone.utc) + timedelta(days=2),  # T+2 settlement
            status="completed",
            reference=f"{action.value.upper()}-{symbol}",
            notes=notes,
            executed_at=datetime.now(timezone.utc),
        )

        self.investment_transactions[account_id].append(transaction)

        return transaction_id

    async def deposit_funds(
        self, account_id: str, amount: Decimal, source: str = "bank_transfer"
    ) -> Dict[str, Any]:
        """
        Deposit funds into investment account.

        Args:
            account_id: Account identifier
            amount: Deposit amount
            source: Source of funds

        Returns:
            Deposit result
        """
        if account_id not in self.investment_accounts:
            return {"success": False, "error": "Account not found"}

        account = self.investment_accounts[account_id]

        if amount <= 0:
            return {"success": False, "error": "Amount must be greater than zero"}

        # Update account balances
        account.cash_balance += amount
        account.current_value += amount
        account.total_deposits += amount
        account.last_updated = datetime.now(timezone.utc)

        # Record transaction
        transaction_id = await self._record_transaction(
            account_id,
            TransactionAction.TRANSFER_IN,
            "CASH",
            amount,
            Decimal("1.0"),
            amount,
            f"Deposit from {source}",
        )

        logger.info(f"Deposited ${amount} into account {account_id}")

        return {
            "success": True,
            "account_id": account_id,
            "amount": float(amount),
            "new_cash_balance": float(account.cash_balance),
            "new_account_value": float(account.current_value),
            "transaction_id": transaction_id,
            "source": source,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def execute_trade(
        self,
        account_id: str,
        symbol: str,
        action: TransactionAction,
        quantity: Decimal,
        order_type: str = "market",
        limit_price: Optional[Decimal] = None,
    ) -> Dict[str, Any]:
        """
        Execute a trade (buy/sell).

        Args:
            account_id: Account identifier
            symbol: Security symbol
            action: Buy or sell
            quantity: Number of shares/units
            order_type: Order type (market, limit)
            limit_price: Limit price for limit orders

        Returns:
            Trade execution result
        """
        if account_id not in self.investment_accounts:
            return {"success": False, "error": "Account not found"}

        if symbol not in self.securities:
            return {"success": False, "error": f"Security {symbol} not found"}

        account = self.investment_accounts[account_id]
        security = self.securities[symbol]

        if quantity <= 0:
            return {"success": False, "error": "Quantity must be greater than zero"}

        # Get current price
        current_price = security.last_price
        if order_type == "limit" and limit_price:
            current_price = limit_price

        # Calculate total amount
        total_amount = quantity * current_price

        if action == TransactionAction.BUY:
            # Check if enough cash
            if account.cash_balance < total_amount:
                return {
                    "success": False,
                    "error": f"Insufficient cash. Available: ${account.cash_balance}, Required: ${total_amount}",
                }

            # Execute buy
            account.cash_balance -= total_amount

            # Update holdings
            current_holding = account.holdings.get(symbol, Decimal("0.0"))
            account.holdings[symbol] = current_holding + quantity

            # Update invested value
            account.invested_value += total_amount

        elif action == TransactionAction.SELL:
            # Check if enough shares
            current_holding = account.holdings.get(symbol, Decimal("0.0"))
            if current_holding < quantity:
                return {
                    "success": False,
                    "error": f"Insufficient shares. Available: {current_holding}, Requested: {quantity}",
                }

            # Execute sell
            account.cash_balance += total_amount

            # Update holdings
            account.holdings[symbol] = current_holding - quantity
            if account.holdings[symbol] == 0:
                del account.holdings[symbol]

            # Update invested value
            account.invested_value -= total_amount

        else:
            return {"success": False, "error": f"Invalid action: {action}"}

        # Update current value
        account.current_value = account.cash_balance + account.invested_value

        # Update last updated
        account.last_updated = datetime.now(timezone.utc)

        # Recalculate allocation
        account.allocation = self._calculate_portfolio_allocation(account)

        # Record transaction
        transaction_id = await self._record_transaction(
            account_id,
            action,
            symbol,
            quantity,
            current_price,
            total_amount,
            f"{action.value} {quantity} shares of {symbol}",
        )

        logger.info(
            f"Executed {action.value} trade for {quantity} shares of {symbol} in account {account_id}"
        )

        return {
            "success": True,
            "account_id": account_id,
            "transaction_id": transaction_id,
            "action": action.value,
            "symbol": symbol,
            "quantity": float(quantity),
            "price": float(current_price),
            "total_amount": float(total_amount),
            "new_cash_balance": float(account.cash_balance),
            "new_holdings": {k: float(v) for k, v in account.holdings.items()},
            "new_account_value": float(account.current_value),
            "execution_time": datetime.now(timezone.utc).isoformat(),
        }

    async def rebalance_portfolio(self, account_id: str) -> Dict[str, Any]:
        """
        Rebalance portfolio to target allocation.

        Args:
            account_id: Account identifier

        Returns:
            Rebalancing result
        """
        if account_id not in self.investment_accounts:
            return {"success": False, "error": "Account not found"}

        account = self.investment_accounts[account_id]

        if not account.allocation:
            return {"success": False, "error": "No allocation model found for account"}

        total_value = account.current_value
        if total_value == 0:
            return {"success": False, "error": "Account has no value"}

        # Calculate target values and differences
        rebalancing_actions = []
        cash_needed = Decimal("0.0")
        cash_generated = Decimal("0.0")

        for allocation in account.allocation:
            current_value = allocation.value
            target_value = total_value * allocation.target_percentage

            difference = target_value - current_value
            difference_percentage = difference / total_value if total_value > 0 else Decimal("0.0")

            if abs(difference_percentage) > Decimal("0.05"):  # 5% threshold
                # Determine securities to buy/sell for this asset class
                securities_in_class = [
                    (symbol, self.securities[symbol])
                    for symbol in account.holdings.keys()
                    if symbol in self.securities
                    and self.securities[symbol].asset_class == allocation.asset_class
                ]

                if difference > 0:
                    # Need to buy
                    cash_needed += difference

                    # Find appropriate security to buy
                    if securities_in_class:
                        # Buy more of existing security
                        symbol, security = securities_in_class[0]
                        quantity = difference / security.last_price
                        rebalancing_actions.append(
                            {
                                "action": "buy",
                                "symbol": symbol,
                                "quantity": float(quantity),
                                "amount": float(difference),
                                "reason": f"Rebalance {allocation.asset_class.value} to target",
                            }
                        )

                elif difference < 0:
                    # Need to sell
                    cash_generated += abs(difference)

                    # Sell proportionally from securities in this class
                    for symbol, security in securities_in_class:
                        if symbol in account.holdings:
                            holding_value = account.holdings[symbol] * security.last_price
                            if holding_value > 0:
                                sell_percentage = abs(difference) / sum(
                                    account.holdings[s] * self.securities[s].last_price
                                    for s, _ in securities_in_class
                                )
                                sell_value = holding_value * sell_percentage
                                quantity = sell_value / security.last_price

                                rebalancing_actions.append(
                                    {
                                        "action": "sell",
                                        "symbol": symbol,
                                        "quantity": float(quantity),
                                        "amount": float(sell_value),
                                        "reason": f"Rebalance {allocation.asset_class.value} to target",
                                    }
                                )

        # Check if rebalancing is needed
        if not rebalancing_actions:
            return {
                "success": True,
                "account_id": account_id,
                "rebalanced": False,
                "reason": "Portfolio within acceptable range of target allocation",
            }

        # Check cash availability
        if cash_needed > account.cash_balance:
            return {
                "success": False,
                "error": f"Insufficient cash for rebalancing. Needed: ${cash_needed}, Available: ${account.cash_balance}",
                "cash_needed": float(cash_needed),
                "cash_available": float(account.cash_balance),
            }

        # Execute rebalancing trades
        executed_trades = []
        for action in rebalancing_actions:
            trade_action = (
                TransactionAction.BUY if action["action"] == "buy" else TransactionAction.SELL
            )

            trade_result = await self.execute_trade(
                account_id,
                action["symbol"],
                trade_action,
                Decimal(str(action["quantity"])),
                "market",
            )

            if trade_result["success"]:
                executed_trades.append(trade_result)
            else:
                logger.error(f"Failed to execute rebalancing trade: {trade_result.get('error')}")

        # Update allocation after rebalancing
        account.allocation = self._calculate_portfolio_allocation(account)

        logger.info(
            f"Rebalanced portfolio for account {account_id}: {len(executed_trades)} trades executed"
        )

        return {
            "success": True,
            "account_id": account_id,
            "rebalanced": True,
            "executed_trades": len(executed_trades),
            "trades": executed_trades,
            "new_allocation": [
                {
                    "asset_class": item.asset_class.value,
                    "target_percentage": float(item.target_percentage),
                    "current_percentage": float(item.current_percentage),
                    "value": float(item.value),
                }
                for item in account.allocation
            ],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def create_investment_goal(
        self,
        account_id: str,
        name: str,
        target_amount: Decimal,
        target_date: datetime,
        monthly_contribution: Decimal,
        risk_profile: Optional[InvestmentRiskProfile] = None,
    ) -> Dict[str, Any]:
        """
        Create an investment goal.

        Args:
            account_id: Account identifier
            name: Goal name
            target_amount: Target amount
            target_date: Target date
            monthly_contribution: Monthly contribution
            risk_profile: Risk profile for this goal

        Returns:
            Goal creation result
        """
        if account_id not in self.investment_accounts:
            return {"success": False, "error": "Account not found"}

        account = self.investment_accounts[account_id]

        # Use account risk profile if not specified
        if risk_profile is None:
            risk_profile = account.risk_profile

        # Calculate current amount (use account value for now)
        current_amount = account.current_value

        # Calculate progress
        progress_percentage = (
            current_amount / target_amount if target_amount > 0 else Decimal("0.0")
        )

        # Generate goal ID
        goal_id = f"GOAL{datetime.now(timezone.utc).strftime('%Y%m%d')}_{len(self.investment_goals) + 1:04d}"

        # Create goal
        goal = InvestmentGoal(
            goal_id=goal_id,
            account_id=account_id,
            name=name,
            target_amount=target_amount,
            current_amount=current_amount,
            target_date=target_date,
            monthly_contribution=monthly_contribution,
            risk_profile=risk_profile,
            progress_percentage=progress_percentage,
        )

        self.investment_goals[goal_id] = goal

        logger.info(f"Created investment goal {goal_id} for account {account_id}")

        return {
            "success": True,
            "goal_id": goal_id,
            "name": name,
            "target_amount": float(target_amount),
            "current_amount": float(current_amount),
            "target_date": target_date.isoformat(),
            "monthly_contribution": float(monthly_contribution),
            "progress_percentage": float(progress_percentage),
            "risk_profile": risk_profile.value,
            "years_to_goal": (target_date.year - datetime.now(timezone.utc).year),
            "recommended_portfolio": [
                {
                    "asset_class": item.asset_class.value,
                    "target_percentage": float(item.target_percentage),
                }
                for item in self.portfolio_models.get(risk_profile.value, [])
            ],
        }

    async def get_investment_recommendations(
        self, account_id: str, recommendation_type: str = "portfolio"
    ) -> Dict[str, Any]:
        """
        Get investment recommendations.

        Args:
            account_id: Account identifier
            recommendation_type: Type of recommendation

        Returns:
            Investment recommendations
        """
        if account_id not in self.investment_accounts:
            return {"success": False, "error": "Account not found"}

        account = self.investment_accounts[account_id]

        recommendations = []

        if recommendation_type == "portfolio":
            # Portfolio optimization recommendations
            for allocation in account.allocation:
                deviation = allocation.current_percentage - allocation.target_percentage
                if abs(deviation) > Decimal("0.05"):  # More than 5% deviation
                    if deviation > 0:
                        recommendations.append(
                            {
                                "type": "rebalance",
                                "action": "reduce",
                                "asset_class": allocation.asset_class.value,
                                "current_percentage": float(allocation.current_percentage),
                                "target_percentage": float(allocation.target_percentage),
                                "deviation": float(deviation),
                                "suggestion": f"Reduce exposure to {allocation.asset_class.value} by selling some holdings",
                            }
                        )
                    else:
                        recommendations.append(
                            {
                                "type": "rebalance",
                                "action": "increase",
                                "asset_class": allocation.asset_class.value,
                                "current_percentage": float(allocation.current_percentage),
                                "target_percentage": float(allocation.target_percentage),
                                "deviation": float(deviation),
                                "suggestion": f"Increase exposure to {allocation.asset_class.value} by buying more",
                            }
                        )

        elif recommendation_type == "securities":
            # Security-specific recommendations
            # Look for undervalued securities
            for symbol, security in self.securities.items():
                # Simple valuation metric (would be more sophisticated in production)
                if security.dividend_yield > Decimal("0.03"):  # High dividend yield
                    recommendations.append(
                        {
                            "type": "security",
                            "action": "buy",
                            "symbol": symbol,
                            "name": security.name,
                            "reason": "Attractive dividend yield",
                            "dividend_yield": float(security.dividend_yield),
                            "current_price": float(security.last_price),
                        }
                    )

        elif recommendation_type == "strategy":
            # Strategy recommendations based on goals
            goals = [g for g in self.investment_goals.values() if g.account_id == account_id]

            for goal in goals:
                years_to_goal = goal.target_date.year - datetime.now(timezone.utc).year

                if years_to_goal < 5:
                    # Short-term goal
                    recommendations.append(
                        {
                            "type": "strategy",
                            "goal": goal.name,
                            "time_horizon": f"{years_to_goal} years",
                            "suggestion": "Consider more conservative allocation as goal approaches",
                            "recommended_risk_profile": "conservative",
                            "current_risk_profile": goal.risk_profile.value,
                        }
                    )
                elif years_to_goal >= 10:
                    # Long-term goal
                    recommendations.append(
                        {
                            "type": "strategy",
                            "goal": goal.name,
                            "time_horizon": f"{years_to_goal} years",
                            "suggestion": "Consider dollar-cost averaging for long-term growth",
                            "recommended_strategy": "dollar_cost_averaging",
                            "description": self.investment_strategies["dollar_cost_averaging"][
                                "description"
                            ],
                        }
                    )

        # Add market outlook
        recommendations.append(
            {
                "type": "market_outlook",
                "market_trend": self.market_data["trend"],
                "volatility": self.market_data["volatility"],
                "recommendation": "Consider diversification across asset classes",
                "timestamp": self.market_data["last_updated"],
            }
        )

        return {
            "success": True,
            "account_id": account_id,
            "recommendation_type": recommendation_type,
            "recommendations": recommendations,
            "count": len(recommendations),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    async def get_portfolio_performance(
        self, account_id: str, period: str = "ytd"  # ytd, 1y, 3y, 5y, all
    ) -> Dict[str, Any]:
        """
        Get portfolio performance metrics.

        Args:
            account_id: Account identifier
            period: Performance period

        Returns:
            Performance metrics
        """
        if account_id not in self.investment_accounts:
            return {"success": False, "error": "Account not found"}

        account = self.investment_accounts[account_id]

        # Calculate performance metrics (simulated for demonstration)
        # In production, this would use actual historical data

        performance_data = {
            "ytd": {
                "return": Decimal("0.085"),  # 8.5%
                "benchmark_return": Decimal("0.075"),  # 7.5%
                "volatility": Decimal("0.12"),  # 12%
                "sharpe_ratio": Decimal("0.71"),
                "max_drawdown": Decimal("0.08"),  # 8%
            },
            "1y": {
                "return": Decimal("0.125"),
                "benchmark_return": Decimal("0.115"),
                "volatility": Decimal("0.15"),
                "sharpe_ratio": Decimal("0.83"),
                "max_drawdown": Decimal("0.12"),
            },
            "3y": {
                "return": Decimal("0.095"),
                "benchmark_return": Decimal("0.085"),
                "volatility": Decimal("0.18"),
                "sharpe_ratio": Decimal("0.53"),
                "max_drawdown": Decimal("0.20"),
            },
            "5y": {
                "return": Decimal("0.082"),
                "benchmark_return": Decimal("0.072"),
                "volatility": Decimal("0.16"),
                "sharpe_ratio": Decimal("0.51"),
                "max_drawdown": Decimal("0.25"),
            },
        }

        period_data = performance_data.get(period, performance_data["ytd"])

        # Calculate additional metrics
        total_return_percentage = (
            account.total_return / account.total_deposits
            if account.total_deposits > 0
            else Decimal("0.0")
        )

        return {
            "success": True,
            "account_id": account_id,
            "period": period,
            "performance": {
                "account_return": float(period_data["return"]),
                "benchmark_return": float(period_data["benchmark_return"]),
                "alpha": float(
                    period_data["return"] - period_data["benchmark_return"]
                ),  # Excess return
                "volatility": float(period_data["volatility"]),
                "sharpe_ratio": float(period_data["sharpe_ratio"]),
                "max_drawdown": float(period_data["max_drawdown"]),
            },
            "account_metrics": {
                "current_value": float(account.current_value),
                "total_deposits": float(account.total_deposits),
                "total_withdrawals": float(account.total_withdrawals),
                "total_return": float(account.total_return),
                "total_return_percentage": float(total_return_percentage * 100),
                "annual_return": float(account.annual_return * 100),
                "cash_balance": float(account.cash_balance),
                "invested_value": float(account.invested_value),
            },
            "allocation": [
                {
                    "asset_class": item.asset_class.value,
                    "target_percentage": float(item.target_percentage),
                    "current_percentage": float(item.current_percentage),
                    "value": float(item.value),
                }
                for item in account.allocation
            ],
            "holdings": [
                {
                    "symbol": symbol,
                    "name": (
                        self.securities[symbol].name if symbol in self.securities else "Unknown"
                    ),
                    "quantity": float(quantity),
                    "current_price": float(
                        self.securities[symbol].last_price if symbol in self.securities else 0
                    ),
                    "value": float(
                        quantity
                        * (self.securities[symbol].last_price if symbol in self.securities else 0)
                    ),
                    "asset_class": (
                        self.securities[symbol].asset_class.value
                        if symbol in self.securities
                        else "unknown"
                    ),
                }
                for symbol, quantity in account.holdings.items()
            ],
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    async def process(self, message: AgentMessage) -> AgentResponse:
        """
        Process investment-related requests.

        Args:
            message: AgentMessage with investment request

        Returns:
            AgentResponse with investment results
        """
        start_time = datetime.now(timezone.utc)

        try:
            content = message.content
            if not isinstance(content, dict):
                return AgentResponse(
                    success=False,
                    error="Message content must be a dictionary",
                    agent_id=self.agent_id,
                    execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                )

            action = content.get("action", "")

            if action == "create_account":
                required_fields = ["customer_id", "account_type"]
                missing_fields = [f for f in required_fields if f not in content]

                if missing_fields:
                    return AgentResponse(
                        success=False,
                        error=f"Missing required fields: {', '.join(missing_fields)}",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse account type
                try:
                    account_type = InvestmentAccountType(content["account_type"])
                except ValueError:
                    return AgentResponse(
                        success=False,
                        error=f"Invalid account type: {content['account_type']}",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse risk profile
                risk_profile = InvestmentRiskProfile.MODERATE
                if "risk_profile" in content:
                    try:
                        risk_profile = InvestmentRiskProfile(content["risk_profile"])
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error=f"Invalid risk profile: {content['risk_profile']}",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                # Parse initial deposit
                initial_deposit = Decimal("0.0")
                if "initial_deposit" in content:
                    try:
                        initial_deposit = Decimal(str(content["initial_deposit"]))
                    except:
                        return AgentResponse(
                            success=False,
                            error="Invalid initial deposit format",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                result = await self.create_investment_account(
                    customer_id=content["customer_id"],
                    account_type=account_type,
                    nickname=content.get("nickname"),
                    risk_profile=risk_profile,
                    initial_deposit=initial_deposit,
                )

            elif action == "deposit_funds":
                account_id = content.get("account_id")
                amount_str = content.get("amount")
                source = content.get("source", "bank_transfer")

                if not all([account_id, amount_str]):
                    return AgentResponse(
                        success=False,
                        error="account_id and amount are required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                try:
                    amount = Decimal(str(amount_str))
                except:
                    return AgentResponse(
                        success=False,
                        error="Invalid amount format",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                result = await self.deposit_funds(account_id, amount, source)

            elif action == "execute_trade":
                account_id = content.get("account_id")
                symbol = content.get("symbol")
                action_str = content.get("trade_action")
                quantity_str = content.get("quantity")
                order_type = content.get("order_type", "market")
                limit_price_str = content.get("limit_price")

                if not all([account_id, symbol, action_str, quantity_str]):
                    return AgentResponse(
                        success=False,
                        error="account_id, symbol, trade_action, and quantity are required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                try:
                    action_enum = TransactionAction(action_str)
                    quantity = Decimal(str(quantity_str))
                except ValueError:
                    return AgentResponse(
                        success=False,
                        error=f"Invalid trade action or quantity: {action_str}, {quantity_str}",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                limit_price = None
                if limit_price_str:
                    try:
                        limit_price = Decimal(str(limit_price_str))
                    except:
                        return AgentResponse(
                            success=False,
                            error="Invalid limit price format",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                result = await self.execute_trade(
                    account_id, symbol, action_enum, quantity, order_type, limit_price
                )

            elif action == "rebalance_portfolio":
                account_id = content.get("account_id")

                if not account_id:
                    return AgentResponse(
                        success=False,
                        error="account_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                result = await self.rebalance_portfolio(account_id)

            elif action == "create_goal":
                account_id = content.get("account_id")
                name = content.get("name")
                target_amount_str = content.get("target_amount")
                target_date_str = content.get("target_date")
                monthly_contribution_str = content.get("monthly_contribution")
                risk_profile_str = content.get("risk_profile")

                if not all(
                    [account_id, name, target_amount_str, target_date_str, monthly_contribution_str]
                ):
                    return AgentResponse(
                        success=False,
                        error="account_id, name, target_amount, target_date, and monthly_contribution are required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                try:
                    target_amount = Decimal(str(target_amount_str))
                    monthly_contribution = Decimal(str(monthly_contribution_str))
                    target_date = datetime.fromisoformat(target_date_str.replace("Z", "+00:00"))
                except ValueError:
                    return AgentResponse(
                        success=False,
                        error="Invalid numeric or date format",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                risk_profile = None
                if risk_profile_str:
                    try:
                        risk_profile = InvestmentRiskProfile(risk_profile_str)
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error=f"Invalid risk profile: {risk_profile_str}",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                result = await self.create_investment_goal(
                    account_id, name, target_amount, target_date, monthly_contribution, risk_profile
                )

            elif action == "get_recommendations":
                account_id = content.get("account_id")
                recommendation_type = content.get("recommendation_type", "portfolio")

                if not account_id:
                    return AgentResponse(
                        success=False,
                        error="account_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                result = await self.get_investment_recommendations(account_id, recommendation_type)

            elif action == "get_performance":
                account_id = content.get("account_id")
                period = content.get("period", "ytd")

                if not account_id:
                    return AgentResponse(
                        success=False,
                        error="account_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                result = await self.get_portfolio_performance(account_id, period)

            else:
                return AgentResponse(
                    success=False,
                    error=f"Unknown action: {action}. Supported actions: create_account, deposit_funds, execute_trade, rebalance_portfolio, create_goal, get_recommendations, get_performance",
                    agent_id=self.agent_id,
                    execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                )

            execution_time = (datetime.now(timezone.utc) - start_time).total_seconds()

            if result.get("success", False):
                return AgentResponse(
                    success=True,
                    data=result,
                    agent_id=self.agent_id,
                    execution_time=execution_time,
                    next_actions=[],
                )
            else:
                return AgentResponse(
                    success=False,
                    error=result.get("error", "Unknown error"),
                    agent_id=self.agent_id,
                    execution_time=execution_time,
                    next_actions=["retry", "contact_investment_advisor"],
                )

        except Exception as e:
            return await self.handle_error(e, message)

    def get_investment_stats(self) -> Dict[str, Any]:
        """Get investment agent statistics."""
        total_accounts = len(self.investment_accounts)
        total_goals = len(self.investment_goals)

        # Account type distribution
        account_type_counts = defaultdict(int)
        for account in self.investment_accounts.values():
            account_type_counts[account.account_type.value] += 1

        # Risk profile distribution
        risk_profile_counts = defaultdict(int)
        for account in self.investment_accounts.values():
            risk_profile_counts[account.risk_profile.value] += 1

        # Calculate total assets under management
        total_aum = sum(account.current_value for account in self.investment_accounts.values())
        total_deposits = sum(
            account.total_deposits for account in self.investment_accounts.values()
        )
        total_returns = sum(account.total_return for account in self.investment_accounts.values())

        # Calculate average return
        avg_return = total_returns / total_deposits if total_deposits > 0 else 0

        # Count transactions
        total_transactions = sum(len(txns) for txns in self.investment_transactions.values())

        # Security coverage
        securities_count = len(self.securities)

        return {
            "total_accounts": total_accounts,
            "total_goals": total_goals,
            "account_type_distribution": dict(account_type_counts),
            "risk_profile_distribution": dict(risk_profile_counts),
            "total_assets_under_management": float(total_aum),
            "total_deposits": float(total_deposits),
            "total_returns": float(total_returns),
            "average_return": float(avg_return * 100),
            "total_transactions": total_transactions,
            "securities_covered": securities_count,
            "portfolio_models": len(self.portfolio_models),
            "investment_strategies": len(self.investment_strategies),
            "market_status": self.market_data["market_status"],
        }
