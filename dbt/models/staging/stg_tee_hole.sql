select tee_id, hole_number, yardage
from {{ source('raw', 'tee_hole') }}
