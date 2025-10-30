#!/usr/bin/env python3

import re

def fix_insights_code():
    # Read the file
    with open('/app/backend/server.py', 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Pattern 1: Fix the escaped newline in data composition line
    pattern1 = r'insights_parts\.append\(f"• Data composition: \{numeric_count\} numeric, \{categorical_count\} categorical, \{date_count\} date columns\\\\n"\)'
    replacement1 = '''insights_parts.append(f"• Data composition: {numeric_count} numeric, {categorical_count} categorical, {date_count} date columns")
        insights_parts.append("")'''
    
    content = re.sub(pattern1, replacement1, content)
    
    # Pattern 2: Fix the malformed multi-line string in both functions
    # This is the complex pattern that spans multiple lines
    malformed_pattern = r'insights_parts\.append\(f\\"• \{col_name\}: Average = \{mean_val:,.2f\}, Range = \{min_val:,.2f\} to \{max_val:,.2f\}\\"\\)\\n        \\n        # Add categorical insights\\n        if categorical_count > 0 and summary_stats\.get\(\'categorical_summary\'\):\\n            insights_parts\.append\(f\\"\\\\n\*\*Category Insights:\*\*\\"\\)\\n            for col_name, cat_data in list\(summary_stats\[\'categorical_summary\'\]\.items\(\)\)\[:2\]:\\n                top_item = max\(cat_data\.items\(\), key=lambda x: x\[1\]\\)\\n                total_items = len\(cat_data\\)\\n                insights_parts\.append\(f\\"• \{col_name\}: \{total_items\} unique values, most frequent = \'\{top_item\[0\]\}\' \(\{top_item\[1\]\} occurrences\)\\"\\)\\n        \\n        insights_parts\.append\(f\\"\\\\n💡 \*\*Recommendation:\*\* Use the \'Chat with Data\' feature to ask specific questions like:\\\\n  - What are the top performers\?\\\\n  - Show me trends over time\\\\n  - What patterns do you see\?\\"\\)\\n        \\n        insights = \\"\\\\n\\"\.join\(insights_parts\)'
    
    replacement2 = '''insights_parts.append(f"• {col_name}: Average = {mean_val:,.2f}, Range = {min_val:,.2f} to {max_val:,.2f}")
        
        # Add categorical insights
        if categorical_count > 0 and summary_stats.get('categorical_summary'):
            insights_parts.append("")
            insights_parts.append(f"**Category Insights:**")
            for col_name, cat_data in list(summary_stats['categorical_summary'].items())[:2]:
                top_item = max(cat_data.items(), key=lambda x: x[1])
                total_items = len(cat_data)
                insights_parts.append(f"• {col_name}: {total_items} unique values, most frequent = '{top_item[0]}' ({top_item[1]} occurrences)")
        
        insights_parts.append("")
        insights_parts.append("💡 **Recommendation:** Use the 'Chat with Data' feature to ask specific questions like:")
        insights_parts.append("  - What are the top performers?")
        insights_parts.append("  - Show me trends over time")
        insights_parts.append("  - What patterns do you see?")
        
        insights = "\\n".join(insights_parts)'''
    
    content = re.sub(malformed_pattern, replacement2, content, flags=re.DOTALL)
    
    # Write back
    with open('/app/backend/server.py', 'w', encoding='utf-8') as f:
        f.write(content)
    
    print("Fixed insights code")

if __name__ == "__main__":
    fix_insights_code()