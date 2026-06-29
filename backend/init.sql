CREATE DATABASE IF NOT EXISTS voice_assistant DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE voice_assistant;

-- 场景表
CREATE TABLE IF NOT EXISTS scenes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL COMMENT '场景名称',
    description TEXT COMMENT '场景描述',
    preset_config JSON COMMENT '预设配置参数',
    is_preset TINYINT DEFAULT 0 COMMENT '是否预设场景 0=自定义 1=预设',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    update_time DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 预设场景初始化数据
INSERT INTO scenes (name, description, preset_config, is_preset) VALUES
('技术面试', '技术岗位面试场景，侧重技术能力考察', '{"preference": "deep", "dimensions": {"technical": 0.6, "communication": 0.2, "logic": 0.2}}', 1),
('HR面试', '人力资源面试场景，侧重综合素质考察', '{"preference": "friendly", "dimensions": {"character": 0.3, "stability": 0.3, "communication": 0.4}}', 1),
('商务洽谈', '商务沟通场景，侧重需求挖掘与合作推进', '{"preference": "expand", "dimensions": {"demand_match": 0.5, "communication": 0.3, "cooperation_intent": 0.2}}', 1);

-- 上传资料表
CREATE TABLE IF NOT EXISTS materials (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL COMMENT '文件名称',
    file_type VARCHAR(50) NOT NULL COMMENT '文件类型 pdf/docx/md/txt',
    file_path VARCHAR(500) NOT NULL COMMENT '文件存储路径',
    vector_index_path VARCHAR(500) COMMENT '向量索引存储路径',
    scene_id INT COMMENT '关联场景ID',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_scene_id (scene_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 对话主表
CREATE TABLE IF NOT EXISTS conversations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(255) NOT NULL COMMENT '对话标题',
    scene_id INT NOT NULL COMMENT '关联场景ID',
    material_ids JSON COMMENT '关联的资料ID列表',
    config JSON COMMENT '本次对话的配置参数',
    status TINYINT DEFAULT 0 COMMENT '状态 0=进行中 1=已结束',
    audio_path VARCHAR(500) COMMENT '录音文件路径',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    end_time DATETIME,
    INDEX idx_scene_id (scene_id),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 对话内容明细表
CREATE TABLE IF NOT EXISTS chat_messages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    conversation_id INT NOT NULL COMMENT '对话ID',
    speaker TINYINT NOT NULL COMMENT '说话人 0=用户 1=对话对象',
    content TEXT NOT NULL COMMENT '转写内容',
    ai_suggestions JSON COMMENT 'AI生成的建议、提问、评分',
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_conversation_id (conversation_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 评估报告表
CREATE TABLE IF NOT EXISTS evaluation_reports (
    id INT AUTO_INCREMENT PRIMARY KEY,
    conversation_id INT NOT NULL UNIQUE COMMENT '对话ID',
    total_score FLOAT NOT NULL COMMENT '综合总分',
    dimension_scores JSON COMMENT '各维度得分',
    advantages TEXT COMMENT '亮点总结',
    risks TEXT COMMENT '风险点总结',
    follow_up TEXT COMMENT '待跟进问题',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_conversation_id (conversation_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 系统配置表
CREATE TABLE IF NOT EXISTS system_configs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    config_key VARCHAR(100) NOT NULL UNIQUE COMMENT '配置键',
    config_value TEXT COMMENT '配置值',
    description VARCHAR(255) COMMENT '配置描述',
    update_time DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 初始化默认配置
INSERT INTO system_configs (config_key, config_value, description) VALUES
('ali_api_key', 'sk-2702af01d3f648e69e948f7f8fb68822', '阿里百炼API密钥'),
('storage_path', './storage', '文件存储根路径'),
('model_version', 'qwen3.7-plus', '大模型版本');
