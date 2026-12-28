select result_code, direction, landed, is_playable
from {{ source('raw', 'shot_result') }}
