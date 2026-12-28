select *
from {{ ref('fct_hole') }}
where lost_putting + lost_penalties + lost_reaching_green != to_par
    or (putts is not null and penalties is not null and lost_reaching_green is null)
