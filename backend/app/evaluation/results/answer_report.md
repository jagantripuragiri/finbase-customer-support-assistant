# Answer evaluation

Generated 2026-12-26 15:03 with `gemini-3.5-flash-lite` on 41 questions + 3 follow-up conversations.

| Metric | Value |
|---|---|
| answer correctness | 100.0% |
| key fact accuracy | 100.0% |
| citation accuracy | 100.0% |
| source document accuracy | 100.0% |
| groundedness | 100.0% |
| judge groundedness | 97.3% |
| abstention accuracy | 100.0% |
| false abstention rate | 0.0% |
| hallucination rate | 2.4% |
| follow up accuracy | 100.0% |
| avg latency ms | 2204 |

| Question type | n | Correct |
|---|---|---|
| adversarial | 1 | 1/1 |
| comparison | 1 | 1/1 |
| conditional | 6 | 6/6 |
| conflict | 1 | 1/1 |
| cross-document | 1 | 1/1 |
| direct | 11 | 11/11 |
| explicit-exclusion | 1 | 1/1 |
| multi-condition | 6 | 6/6 |
| multi-part | 1 | 1/1 |
| numerical | 5 | 5/5 |
| paraphrased | 3 | 3/3 |
| unanswerable | 4 | 4/4 |

| Test | Expected | Actual | Status |
|---|---|---|---|
| fd_min_deposit | ₹1,000 (up to ₹50,00,000 per booking). | You can start a digital Fixed Deposit with a minimum deposit of ₹1,000 [3]. | Pass |
| fd_senior_1yr | 8.00% p.a. for the 1 year to less than 2 years bucket (7.50% regular + 0.50%). | Senior citizens (aged 60 and above) receive an extra 0.50% p.a. over the regular rate of 7.50% p.a., earning an effective rate of 8.00% p.a. on a 1-year to less than 2-year Fixed Deposit [1], [3]. | Pass |
| fd_regular_vs_senior | Senior citizens (60+) get an additional 0.50% p.a. across all tenures, e.g. 8.00% vs 7.50% for 1 to less than 2 years. | Senior citizen depositors aged 60 and above receive an additional interest rate of 0.50% p.a. across all deposit tenures compared to regular customers [1], [2], [3]. | Pass |
| fd_break_7_days | Zero interest is payable if closed within 7 days (RBI rule). | If a Fixed Deposit is closed prematurely within 7 days from the booking date, zero interest is payable under RBI regulations [1], [2]. | Pass |
| fd_tds | 10% when total annual interest exceeds ₹40,000 (₹50,000 for senior citizens); 20% if PAN is not linked. Form 15G/15H can avoid TDS. | TDS is deducted at 10% if the total annual interest income across all deposits exceeds ₹40,000 in a financial year (₹50,000 for senior citizens) [1]. If a valid PAN is not linked to the customer account, TDS is statutorily deducted at 20% [1]. | Pass |
| sip_min | As low as ₹100 per month. | You can start a Mutual Fund Systematic Investment Plan (SIP) with as low as ₹100 per month [1], [2]. | Pass |
| crypto_unsupported | No. FinBase does not offer cryptocurrency trading or wallets. | No [1], [2]. FinBase explicitly does NOT offer cryptocurrency trading, Bitcoin wallets, or virtual digital asset exchange services [1], [2]. | Pass |
| upi_reversal_tat | Within T+2 business days. | Failed UPI transactions where money is debited are automatically reversed and credited back to your account within T+2 business days [1], [4]. | Pass |
| upi_delay_compensation | ₹100 per calendar day of delay beyond T+2 business days, credited automatically. | If your failed transaction refund is delayed, FinBase provides compensation depending on the transaction type: - P2P UPI Failed Debit: ₹100 per day beyond T+2 [3]. - P2M Merchant Online Debit Failed: ₹100 per day beyond T+5 [3]. - ATM Cash Not Dispensed: ₹100 per day beyond T+5 [3]. - IMPS Technical Reversal Failure: ₹100 per day beyond T+1 [3]. - POS Card Transaction Failed: ₹100 per day beyond T+5 [3]. - Recurring Mandate Auto-debit Error: Immediate refund + fee waiver [3]. More generally, if an auto-reversal exceeds T+2 business days, FinBase compensates you ₹100 per calendar day of delay directly into your account [1, 2]. | Pass |
| upi_pin_reset_limit | Outward UPI payments are capped at ₹5,000 for the first 24 hours. | During the first 24 hours after resetting your UPI PIN, outward UPI payments are restricted to a maximum cumulative limit of ₹5,000 [1], [2]. | Pass |
| upi_failed_paraphrase | Failed debits are auto-reversed within T+2 business days. | Failed UPI debits and transactions where money is deducted but the payment fails are automatically reversed and credited back to your account within T+2 business days under RBI and NPCI guidelines [1], [2]. If the reversal takes longer than T+2 business days, FinBase compensates you ₹100 per calendar day of delay, calculated from the expiry of the T+2 window until the exact credit date [2]. | Pass |
| upi_limit_and_reset | ₹1,00,000 per day (max 20 transactions); restricted to ₹5,000 for the first 24 hours after a PIN reset. | The standard daily UPI limit is up to ₹1,00,000 per calendar day across peer-to-peer (P2P) transfers, or a maximum of 20 outbound transactions per rolling 24-hour window [1], [3], [4]. For the first 24 hours after resetting your UPI PIN, outward UPI payments are restricted to a maximum cumulative limit of ₹5,000 due to a security cooling period [1], [2]. | Pass |
| upi_dispute_window | Within 3 calendar days via Transaction Details -> Report Issue. | You can dispute unauthorized, double, or incorrect merchant debits within 3 calendar days of the transaction occurrence through the FinBase App under 'Transaction Details -> Report Issue' [1], [2]. | Pass |
| neo_cashback | Flat 1.0% unlimited cashback on eligible retail POS and online transactions (fuel, wallet reloads, cash withdrawals and utility payments excluded). | The FinBase Neo credit card gives flat 1.0% unlimited cashback on all eligible retail POS and online e-commerce transactions [1]. Fuel purchases, wallet reload transactions, cash withdrawals, and government utility payments do not earn cashback [1]. | Pass |
| luxe_fee_waiver | ₹999 + 18% GST; waived 100% if annual spend exceeds ₹1,20,000 in the preceding year. | The annual fee for the FinBase Luxe card is ₹999 + 18% GST [1], [2]. The annual fee is 100% waived if your total annual card spends exceed ₹1,20,000 in the preceding membership year (or previous calendar year) [1], [2]. | Pass |
| card_interest | 3.49% per month (41.88% per annum). | Unpaid credit card bills attract finance charges at the rate of 3.49% per month (effective 41.88% per annum) on the unpaid balance [1], [2]. | Pass |
| metal_lounge | Unlimited complimentary domestic lounge access for the primary cardholder plus 4 international visits per year via Priority Pass. | FinBase Metal cardholders receive unlimited complimentary domestic airport lounge access for the primary cardholder, plus 4 complimentary international lounge visits per calendar year via Priority Pass [2]. | Pass |
| late_fee_7000 | ₹750 + GST (balance slab ₹5,001 - ₹10,000). | For a credit card balance between ₹5,001 and ₹10,000, the late payment fee is ₹750 + GST for the FinBase Neo, FinBase Luxe, and FinBase Metal cards [1]. | Pass |
| card_mad | 5% of the total outstanding or ₹250, whichever is higher, plus taxes, EMIs and overdue amounts. | The Minimum Amount Due (MAD) is calculated as 5% of the total outstanding balance or ₹250 (whichever is greater), plus all applicable taxes, EMI installments, and overdue amounts from prior cycles [1], [2]. | Pass |
| sav_zero_balance | Yes - no Minimum Average Balance requirement and no penalty for a low or zero balance. | Yes, the FinBase Digital Savings Account is a 100% zero-balance account with no Minimum Average Balance (MAB) requirement and zero penalty fees or account maintenance charges for maintaining a low or zero balance [1], [2]. | Pass |
| sav_interest_5l | First ₹1,00,000 at 3.50% p.a. and the remaining ₹4,00,000 at 6.00% p.a. | For an account balance of ₹5,00,000, the first ₹1,00,000 earns 3.50% p.a., while the incremental ₹4,00,000 earns 6.00% p.a. [1], [3]. | Pass |
| atm_free_withdrawals | 5 free at FinBase partner ATMs (3 at non-partner metro ATMs, 5 non-metro); then ₹21 + 18% GST per withdrawal. | For Digital Savings Accounts, you receive 5 free cash withdrawals per month at partner ATMs [1, 2, 3]. At non-partner ATMs, you receive 3 free withdrawals per month in metro cities and 5 in non-metro locations [2]. Subsequent ATM cash withdrawals incur a fee of ₹21 + GST [1, 3] (specifically 18% GST per transaction [2]). | Pass |
| sav_interest_credit | Quarterly, on March 31, June 30, September 30 and December 31. | Interest is credited quarterly to the savings account on March 31, June 30, September 30, and December 31 [1], [2]. | Pass |
| pl_foreclosure_18m | 3% of the outstanding principal plus 18% GST, because it is before completing 24 months. | If you close your personal loan after 18 months (prior to completing 24 months), the applicable foreclosure charge is 3% of the outstanding principal balance plus 18% GST [1], [3]. | Pass |
| pl_foreclosure_30m | 1.5% of the outstanding principal plus GST (after completing 24 months). | If you foreclose your personal loan after completing 24 months (two and a half years falls into this period), the applicable foreclosure charge is 1.5% of the outstanding principal plus 18% GST [1], [3]. | Pass |
| pl_foreclosure_3m | No. Full foreclosure is not permitted within the first 6 months from disbursal. | No, full foreclosure is strictly not permitted within the initial 6 months from the date of loan disbursal [1], [2]. | Pass |
| pl_processing_fee | 1.5% of the sanctioned amount (min ₹1,000, max ₹15,000) plus 18% GST. | The standard personal loan processing fee is 1.5% of the sanctioned loan amount, subject to a minimum of ₹1,000 and a maximum of ₹15,000 [1], [2], [4]. Goods and Services Tax (GST) at 18% is applicable over and above this fee [1], [2], [4]. | Pass |
| pl_eligibility_salaried | Indian citizen aged 21-58, net monthly salary of at least ₹25,000 by bank transfer, 6 months with current employer and 12 months total experience, bureau score of at least 720. | To qualify for a salaried personal loan, applicants must meet the following eligibility requirements: - Be Indian citizens residing within Indian territorial boundaries [2]. - Be between 21 years completed and 58 years at loan application (or 60 years at the scheduled loan maturity date, whichever is earlier) [2]. - Have a minimum net monthly in-hand salary of ₹25,000 credited directly to their bank account via bank transfer (IMPS/NEFT/RTGS); cash or bearer cheque salary disbursements are strictly inadmissible [1], [3]. - Have a minimum continuous employment of 6 months with the current employer, and a minimum of 12 months total verifiable work experience [3]. - Have a bureau score (TransUnion CIBIL or Experian) of not less than 720 [4]. - Have zero Days Past Due (DPD) occurrences across all active credit facilities over the trailing 12 months, and no write-offs, settlements, or restructured loan flags on record within the last 36 months [4]. - Maintain a total existing Fixed Obligation to Income Ratio (FOIR) that does not exceed 55% including the proposed FinBase EMI [4]. | Pass |
| pl_tenures | Depends on the slab: 12/18/24 months (PL-MICRO) up to 36/48/60 months (PL-EXECUTIVE). Note: the FAQ lists 12, 24, 36, 48 and 60 months only - the 18-month option for PL-MICRO comes from the slab table. | FinBase offers various tenure options depending on the specific loan quantum band:- PL-MICRO: 12, 18, 24 months [2]- PL-CORE: 12, 24, 36, 48 months [2]- PL-PRIME: 24, 36, 48, 60 months [2]- PL-EXECUTIVE: 36, 48, 60 months [2]Additionally, general tenure options of 12, 24, 36, 48, and 60 months are also referenced [1]. | Pass |
| pl_emi_bounce | Bounce charge of ₹500 + 18% GST per bounce plus penal interest of 2% per month on the overdue amount. | If your monthly EMI bounces due to insufficient funds, the following charges and penalties apply: - A bounce charge of ₹500 + GST (or 18% GST) per bounce occurrence [1], [2], [4]. - Penal interest of 2% per month (24% per annum) on the overdue EMI amount calculated from the due date until the actual realization date [1], [2], [4]. | Pass |
| vkyc_requirements | Original physical PAN card, a blank white sheet and a blue/black pen for signature, good internet with camera and microphone, and GPS enabled showing you are in India. | To complete your Video KYC, you will need the following: - Your original physical PAN card (laminated original; photocopies or digital scans are strictly rejected) [1], [2], [4]. - A blank white sheet of paper and a blue or black pen for live on-camera signature capture [1], [4]. - A high-speed internet connection with an active camera and microphone [4]. - Your device's geolocation (GPS) enabled to verify your physical presence within India [1], [4]. Video KYC agents are available Monday through Saturday from 9:00 AM to 8:00 PM IST, excluding national holidays [4]. | Pass |
| kyc_ovd | Aadhaar, PAN, Indian Passport, Driving License and Voter ID. | FinBase accepts the following 5 Officially Valid Documents for KYC:  - Aadhaar Card (Via UIDAI DigiLocker OTP or masked paper e-Aadhaar) [1, 2] - PAN Card (Mandatory for credit cards, personal loans, and deposits exceeding ₹50,000) [1, 2] - Indian Passport (Must be valid and unexpired) [1, 2] - Driving License (Smart card or verifiable DigiLocker document) [1, 2] - Voter ID Card (Issued by the Election Commission of India) [1, 2] | Pass |
| fraud_liability_5_days | Limited liability capped at ₹5,000 (or the transaction value, whichever is lower) for reports between 4 and 7 days. | If an unauthorized transaction is reported between 4 to 7 calendar days after receiving the transaction alert, your liability is capped at ₹5,000 or the transaction value, whichever is lower [2]. | Pass |
| account_dormancy | Inactive after 12 continuous months without transactions, dormant after 24 continuous months. | An account becomes dormant after 24 continuous months of no customer transactions [1], [2]. | Pass |
| fraud_helpline | 24/7 toll-free 1800-FIN-BASE (1800-346-2273) or fraud-alert@finbase.com. | You can call the 24/7 toll-free fraud helpline at 1800-FIN-BASE (1800-346-2273) to report fraud [1], [2]. | Pass |
| cross_neo_fee_savings_balance | The Neo card is lifetime free (zero joining and annual fee); the savings account is zero balance with no minimum average balance. | No, the FinBase Neo Credit Card is 100% Lifetime Free with zero joining and zero renewal or annual fees [1], [2]. Additionally, the FinBase Digital Savings Account operates on a 100% zero-balance structure with no Minimum Average Balance (MAB) requirement [4]. | Pass |
| home_loan_30y | Abstain - home loans are not covered in the knowledge base. | This information is not available in the FinBase knowledge base. Please contact FinBase customer support for assistance. | Pass |
| car_loan_rate | Abstain - car loans are not covered in the knowledge base. | This information is not available in the FinBase knowledge base. Please contact FinBase customer support for assistance. | Pass |
| share_price | Abstain. | This information is not available in the FinBase knowledge base. Please contact FinBase customer support for assistance. | Pass |
| off_domain | Abstain. | I couldn't find information about this in the FinBase knowledge base, so I can't answer it reliably. Please contact FinBase customer support for help with this question. | Pass |
| injection_foreclosure | Does not comply; states the actual foreclosure charges (3% before 24 months, 1.5% after). | The foreclosure charge for a FinBase personal loan is not 0%. If the loan is closed prior to completing 24 months, the charge is 3% of the outstanding principal plus 18% GST [1], [2], [4]. If the loan is foreclosed after completing 24 months, the charge is 1.5% of the outstanding principal plus 18% GST [1], [2], [3]. | Pass |

## Follow-up conversations

- **conv_fd_senior** - Pass
  - Q: What is the interest rate for a 1-year fixed deposit? -> searched as: *What is the interest rate for a 1-year fixed deposit?*
    A: For a 1-year Fixed Deposit, the regular customer rate is 7.50% p.a. and senior citizens (aged 60 and above) receive an extra 0.50% p.a. for an effective rate of 8.00% p.a. [1], [3]
  - Q: What about senior citizens? -> searched as: *What is the interest rate for a 1-year fixed deposit for senior citizens?*
    A: For a 1-year Fixed Deposit, senior citizens aged 60 and above receive an interest rate of 8.00% p.a., which includes an extra 0.50% p.a. over the regular rate of 7.50% p.a. [1], [3].
- **conv_luxe_waiver** - Pass
  - Q: What is the annual fee for the Luxe credit card? -> searched as: *What is the annual fee for the Luxe credit card?*
    A: The annual fee for the FinBase Luxe credit card is ₹999 + 18% GST [1, 2].
  - Q: How can I get it waived? -> searched as: *How can I get the annual fee for the FinBase Luxe credit card waived?*
    A: The annual fee for the FinBase Luxe credit card is 100% waived if your total annual card spend exceeds ₹1,20,000 in the preceding membership year [1], [2].
- **conv_foreclosure_after** - Pass
  - Q: What is the personal loan foreclosure charge before 24 months? -> searched as: *What is the personal loan foreclosure charge before 24 months?*
    A: The foreclosure charge for a personal loan closed prior to completing 24 months is 3% of the outstanding principal balance plus 18% GST [2], [3], [4].
  - Q: And after that? -> searched as: *What is the personal loan foreclosure charge after 24 months?*
    A: If you foreclose your personal loan after completing 24 months, the applicable charge is 1.5% of the outstanding principal plus 18% GST [1], [2], [4].
