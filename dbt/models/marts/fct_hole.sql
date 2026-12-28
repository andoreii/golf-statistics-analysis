with holes as (
    select
        score.*,
        played.date_key,
        played.tee_id,
        course_hole.par,
        tee_shot.is_playable as tee_shot_is_playable,
        score.strokes - score.putts <= course_hole.par - 2 as is_gir
    from {{ ref('stg_hole_score') }} as score
    inner join {{ ref('stg_round') }} as played using (round_id)
    left join {{ ref('stg_tee') }} as tee using (tee_id)
    left join {{ ref('stg_course_hole') }} as course_hole
        on tee.course_id = course_hole.course_id
        and score.hole_number = course_hole.hole_number
    left join {{ ref('stg_shot_result') }} as tee_shot
        on score.tee_result = tee_shot.result_code
)

select
    round_id,
    date_key,
    tee_id,
    hole_number,
    tee_result,
    approach_result,
    tee_club,
    approach_club,
    strokes,
    putts,
    penalties,
    first_putt_distance_ft,
    approach_distance_yds,
    strokes - par as to_par,
    is_gir,
    if(par > 3, tee_result in ('fairway', 'green'), null) as is_fairway_hit,
    putts >= 3 as is_three_putt,
    -- null when the green was hit, so the average is the scrambling rate
    if(is_gir, null, if(is_gir is null, null, strokes <= par)) as is_scramble,
    not tee_shot_is_playable as is_tee_shot_out,
    -- these three add up to to_par, so they need putts and penalties together
    if(penalties is null, null, putts - 2) as lost_putting,
    if(putts is null, null, penalties) as lost_penalties,
    (strokes - putts - penalties) - (par - 2) as lost_reaching_green
from holes
