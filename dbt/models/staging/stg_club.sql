select club_code, name, club_type, sort_order
from {{ source('raw', 'club') }}
