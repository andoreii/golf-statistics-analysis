select tee.tee_id, count(hole.hole_number) as holes
from {{ ref('dim_tee') }} as tee
left join {{ ref('dim_hole') }} as hole using (tee_id)
group by 1
having count(hole.hole_number) != 18 or count(distinct hole.hole_number) != 18
