select round_id, hole_number
from {{ ref('fct_hole') }}
group by 1, 2
having count(*) > 1
