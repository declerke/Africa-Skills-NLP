-- stg_job_skills: Clean and standardise raw extracted skills

with source as (
    select * from {{ source('africa_skills_raw', 'raw_job_skills') }}
),

cleaned as (
    select
        id               as skill_row_id,
        job_id,
        trim(skill_name) as skill_name,
        coalesce(
            nullif(trim(skill_category), ''),
            'Tool'
        )                as skill_category
    from source
    where
        job_id is not null
        and nullif(trim(skill_name), '') is not null
)

select * from cleaned
