-- For review, not an error: a shot that went out usually costs a penalty stroke.
{{ config(severity='warn') }}

select hole.round_id, hole.hole_number, hole.tee_result, hole.approach_result
from {{ ref('fct_hole') }} as hole
left join {{ ref('dim_shot_result') }} as approach on hole.approach_result = approach.result_code
where (hole.is_tee_shot_out or not approach.is_playable) and hole.penalties = 0
