-- stg_jobs: Clean and standardise raw job postings

with source as (
    select * from {{ source('africa_skills_raw', 'raw_jobs') }}
),

cleaned as (
    select
        id                                            as job_id,
        trim(title)                                   as title,
        trim(company)                                 as company,
        trim(location)                                as location,
        trim(coalesce(salary_text, ''))               as salary_text,

        case
            when salary_kes_monthly < {{ var('salary_kes_min') }}  then null
            when salary_kes_monthly > {{ var('salary_kes_max') }}  then null
            else salary_kes_monthly
        end                                           as salary_kes_monthly,

        trim(coalesce(description, ''))               as description,
        trim(coalesce(posted_date, ''))               as posted_date,
        url,
        source,

        coalesce(
            nullif(trim(seniority_level), ''),
            'Mid'
        )                                             as seniority_level,

        scraped_at::date                              as scraped_date,
        scraped_at
    from source
    where
        id is not null
        and nullif(trim(title), '') is not null
        and nullif(trim(url), '') is not null
)

select * from cleaned
