SELECT auto_id, captured_at, term_months, monthly_payment, interest_rate, insurance
FROM {{source('kavak', 'financialplan')}}