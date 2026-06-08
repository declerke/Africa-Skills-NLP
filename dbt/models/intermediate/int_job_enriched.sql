-- int_job_enriched: Join jobs with their top role classification and skill count

with jobs as (
    select * from {{ ref('stg_jobs') }}
),

roles as (
    select *
    from {{ source('africa_skills_raw', 'raw_job_roles') }}
),

skill_counts as (
    select
        job_id,
        count(*)          as skill_count,
        array_agg(skill_name order by skill_name) as skills_list
    from {{ ref('stg_job_skills') }}
    group by job_id
),

enriched as (
    select
        j.job_id,
        j.title,
        j.company,
        j.location,
        j.salary_text,
        j.salary_kes_monthly,
        j.description,
        j.posted_date,
        j.url,
        j.source,
        j.seniority_level,
        j.scraped_date,
        j.scraped_at,

        coalesce(r.role_label, 'Other')         as role_label,
        coalesce(r.confidence_score, 0.5)       as role_confidence,
        coalesce(sc.skill_count, 0)             as skill_count,
        coalesce(sc.skills_list, '{}')          as skills_list
    from jobs j
    left join roles r on r.job_id = j.job_id
    left join skill_counts sc on sc.job_id = j.job_id
)

select * from enriched
