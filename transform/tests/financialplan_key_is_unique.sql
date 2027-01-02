SELECT auto_id, captured_at, term_months, COUNT(*)
FROM {{ref('stg_kavak__financialplan')}}
GROUP BY auto_id, captured_at, term_months
HAVING COUNT(*) > 1