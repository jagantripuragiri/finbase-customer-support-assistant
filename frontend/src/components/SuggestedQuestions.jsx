export const CATEGORIES = [
  { key: "fixed_deposits_wealth", label: "Fixed Deposits & Wealth", hint: "Interest rates, TDS, SIP & gold",
    question: "What interest rate does a senior citizen get on a 1-year fixed deposit?" },
  { key: "payments_upi", label: "Payments & UPI", hint: "Limits, failed payments, refunds",
    question: "What happens when a UPI payment fails after the amount is debited?" },
  { key: "credit_cards", label: "Credit Cards", hint: "Fees, cashback, lounge access",
    question: "What is the annual fee of the Luxe card and how can it be waived?" },
  { key: "savings_banking", label: "Savings Accounts", hint: "Interest slabs, ATM & transfers",
    question: "Is the FinBase savings account a zero balance account?" },
  { key: "personal_loans", label: "Personal Loans", hint: "EMI, fees & foreclosure",
    question: "What are the foreclosure charges for a personal loan?" },
  { key: "kyc_security", label: "KYC & Security", hint: "Verification and fraud",
    question: "What documents are required for Video KYC?" },
];

export const STARTER_QUESTIONS = [
  "What is the minimum fixed deposit amount?",
  "What happens when a UPI payment fails after the amount is debited?",
  "What are the foreclosure charges for a personal loan?",
  "What documents are required for Video KYC?",
  "Does FinBase offer a 30-year home loan?",
];

export function CategoryList({ onAsk, disabled }) {
  return (
    <div className="category-list">
      {CATEGORIES.map((c) => (
        <button key={c.key} className="category-card" onClick={() => onAsk(c.question)} disabled={disabled}
          title={`Ask: ${c.question}`}>
          <span className={`category-swatch cat-${c.key}`} aria-hidden="true" />
          <span>
            <span className="category-label">{c.label}</span>
            <span className="category-hint">{c.hint}</span>
          </span>
        </button>
      ))}
    </div>
  );
}

export default function SuggestedQuestions({ onAsk, disabled }) {
  return (
    <div className="suggestions">
      {STARTER_QUESTIONS.map((q) => (
        <button key={q} className="suggestion" onClick={() => onAsk(q)} disabled={disabled}>
          {q}
        </button>
      ))}
    </div>
  );
}
