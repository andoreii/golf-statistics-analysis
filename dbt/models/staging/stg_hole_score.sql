select
    round_id,
    hole_number,
    strokes,
    putts,
    penalties,
    first_putt_distance_ft,
    tee_result,
    tee_club,
    approach_distance_yds,
    approach_result,
    approach_club
from {{ source('raw', 'hole_score') }}
