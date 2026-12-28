select
    shot,
    direction,
    landing,
    count(*) as shots,
    count(*) / sum(count(*)) over (partition by shot) as share
from {{ ref('shots') }}
group by shot, direction, landing
