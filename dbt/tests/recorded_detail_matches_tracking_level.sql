-- Rounds tracked with putts, or in full, should not have holes missing them.
select hole.round_id, hole.hole_number
from {{ ref('fct_hole') }} as hole
inner join {{ ref('fct_round') }} as played using (round_id)
where (played.tracking_level in ('putts', 'full') and hole.putts is null)
    or (played.tracking_level = 'full' and (hole.penalties is null or hole.tee_result is null))
