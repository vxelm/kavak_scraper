SELECT auto_id, captured_at, COUNT(*)
FROM {{ref('stg_kavak__autosnapshot')}}
GROUP BY auto_id, captured_at
HAVING COUNT(*) > 1