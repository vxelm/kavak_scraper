SELECT auto_id, captured_at, price, service_fee, upfront_sim, upfront_min, upfront_max, discount_offer, is_reserved, plans_observed_at
FROM {{source('kavak', 'autosnapshot')}}