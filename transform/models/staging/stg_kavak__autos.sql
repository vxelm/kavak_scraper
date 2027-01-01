SELECT id AS auto_id, url, brand, model, version, year, km, gear, type, city, branch, details
FROM {{source('kavak', 'auto')}}