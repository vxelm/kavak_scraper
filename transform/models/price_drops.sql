SELECT a.auto_id, 
        c.brand, c.model, c.year,
        a.captured_at AS date_one, 
        b.captured_at AS date_two, 
        a.price AS price_before, 
        b.price AS price_after,
        a.price - b.price AS price_drop,
        round(100.0 * (a.price - b.price) / a.price, 1) AS drop_pct
FROM {{ source('kavak', 'autosnapshot')}} a 
INNER JOIN {{ source('kavak', 'autosnapshot') }} b ON a.auto_id = b.auto_id AND a.price > b.price
INNER JOIN {{ source('kavak', 'auto')}} c ON a.auto_id=c.id
WHERE a.captured_at=
(SELECT MAX(captured_at) 
    FROM {{source('kavak', 'autosnapshot')}} 
    WHERE captured_at < (SELECT MAX(captured_at) FROM {{source('kavak', 'autosnapshot')}})) 
AND b.captured_at = (SELECT MAX(captured_at) FROM {{source('kavak', 'autosnapshot')}})
ORDER BY drop_pct DESC