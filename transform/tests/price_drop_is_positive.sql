SELECT auto_id, price_drop 
FROM {{ref('price_drops')}}
WHERE price_drop <= 0