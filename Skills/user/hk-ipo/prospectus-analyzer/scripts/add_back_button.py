# -*- coding: utf-8 -*-
"""
批量给HTML文件添加返回主页按钮
"""
import os
import re

# 返回按钮HTML
back_button_html = '''    <a href="../hkipo-website/index.html" class="back-button">← 返回主页</a>

'''

# 返回按钮CSS
back_button_css = '''
        .back-button {
            display: inline-block;
            background: rgba(255, 255, 255, 0.9);
            color: #667eea;
            padding: 12px 24px;
            border-radius: 25px;
            text-decoration: none;
            font-weight: 600;
            margin-bottom: 20px;
            transition: all 0.3s ease;
            box-shadow: 0 4px 15px rgba(0, 0, 0, 0.1);
        }

        .back-button:hover {
            transform: translateY(-2px);
            box-shadow: 0 6px 20px rgba(0, 0, 0, 0.15);
            background: white;
        }
'''

# HTML目录
html_dirs = [
    'd:/DiskD/ClawData/WorkBuddy/.workbuddy/skills/hk-ipo/reports',
    'd:/DiskD/ClawData/WorkBuddy/.workbuddy/skills/hk-ipo/prospectus-analyzer/reports'
]

for html_dir in html_dirs:
    print(f"\n处理目录: {html_dir}")
    
    for filename in os.listdir(html_dir):
        if not filename.endswith('.html'):
            continue
        
        filepath = os.path.join(html_dir, filename)
        
        # 跳过subscription_strategy.html（已经处理过了）
        if filename == 'subscription_strategy.html':
            continue
        
        print(f"  处理文件: {filename}")
        
        # 读取文件
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 检查是否已经有返回按钮
        if 'back-button' in content or '返回主页' in content:
            print(f"    跳过（已有返回按钮）")
            continue
        
        # 在<body>标签后添加返回按钮
        if '<body>' in content:
            content = content.replace('<body>', f'<body>\n{back_button_html}')
        elif '<body ' in content:
            # 处理带有属性的body标签
            pattern = r'(<body[^>]*>)'
            match = re.search(pattern, content)
            if match:
                body_tag = match.group(1)
                new_body_tag = f'{body_tag}\n{back_button_html}'
                content = content.replace(body_tag, new_body_tag)
        
        # 在</style>标签前添加返回按钮的CSS
        if '</style>' in content and '.back-button' not in content:
            content = content.replace('</style>', f'{back_button_css}\n    </style>')
        
        # 保存文件
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        
        print(f"    完成")

print("\n所有文件处理完成！")
