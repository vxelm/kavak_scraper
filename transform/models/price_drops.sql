SELECT a.auto_id, 
        c.brand, c.model, c.year,
        a.captured_at AS date_one, 
        b.captured_at AS date_two, 
        a.price AS price_before, 
        b.price AS price_after,
        a.price - b.price AS price_drop,
        round(100.0 * (a.price - b.price) / a.price, 1) AS drop_pct
FROM {{ ref('stg_kavak__autosnapshot')}} a 
INNER JOIN {{ ref('stg_kavak__autosnapshot') }} b ON a.auto_id = b.auto_id AND a.price > b.price
INNER JOIN {{ ref('stg_kavak__autos')}} c ON a.auto_id=c.auto_id
WHERE a.captured_at=
(SELECT MAX(captured_at) 
    FROM {{ref('stg_kavak__autosnapshot')}} 
    WHERE captured_at < (SELECT MAX(captured_at) FROM {{ref('stg_kavak__autosnapshot')}})) 
AND b.captured_at = (SELECT MAX(captured_at) FROM {{ref('stg_kavak__autosnapshot')}})
ORDER BY drop_pct DESC