import type { BasePaginatorResponse, BaseResponse } from './base'

export type SkillFile = { path: string; content?: string; encoding?: 'base64'; size: number; sha256: string; storage?: string }
export type SkillReference = { id: string; name: string; type: string }
export type Skill = { id: string; display_name: string; original_name: string; description: string; storage_prefix: string; workspace_path?: string; draft_files: SkillFile[]; draft_manifest: Array<Record<string, any>>; working_tree_status: 'synced' | 'external_modified' | 'unavailable' | 'invalid'; working_tree_skill_md_hash: string; working_tree_package_hash: string; references?: SkillReference[]; duplicate_candidates?: string[]; default_version_id: string | null; status: 'draft' | 'archived'; skill_md_hash: string; package_hash: string; static_scan_status: string; static_scan_report: Record<string, any>; static_risk_level?: string; llm_scan_status: string; llm_scan_report: Record<string, any>; llm_report_language?: string; version_count: number; updated_at: number; created_at: number }
export type SkillVersion = { id: string; skill_id: string; version_number: number; parent_version_id: string | null; manifest: Array<Record<string, any>>; skill_md_hash: string; package_hash: string; commit_message: string; static_scan_report: Record<string, any>; llm_scan_report: Record<string, any>; llm_report_language?: string; is_default: boolean; changed_file_count: number; changed_file_paths: string[]; deleted_file_paths: string[]; created_at: number }
export type SkillResponse = BaseResponse<Skill>
export type SkillsResponse = BasePaginatorResponse<Skill>
export type SkillVersionsResponse = BaseResponse<SkillVersion[]>
