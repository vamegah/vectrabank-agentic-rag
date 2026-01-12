"""
Configuration module entry point for CLI operations
"""
import argparse
import sys
import json
import yaml
from pathlib import Path
from typing import Optional

from .manager import config_manager
from .utils import ConfigTemplateGenerator, validate_config_file, mask_sensitive_config


def main():
    parser = argparse.ArgumentParser(
        description="VectraBank Configuration Management CLI"
    )
    parser.add_argument(
        "--env", 
        choices=["development", "staging", "production"],
        default="development",
        help="Environment to use"
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Commands")
    
    # Validate command
    validate_parser = subparsers.add_parser("validate", help="Validate configuration")
    validate_parser.add_argument(
        "config_file", 
        nargs="?", 
        help="Config file to validate (default: all)"
    )
    
    # Generate template command
    template_parser = subparsers.add_parser("template", help="Generate config template")
    template_parser.add_argument(
        "config_type", 
        choices=["base", "environment", "agent", "feature"],
        help="Type of configuration template"
    )
    template_parser.add_argument(
        "--output", "-o", 
        help="Output file (default: stdout)"
    )
    
    # Show config command
    show_parser = subparsers.add_parser("show", help="Show current configuration")
    show_parser.add_argument(
        "--section", 
        help="Show specific configuration section"
    )
    show_parser.add_argument(
        "--mask", 
        action="store_true",
        help="Mask sensitive values"
    )
    
    # Check feature flag command
    feature_parser = subparsers.add_parser("feature", help="Check feature flag")
    feature_parser.add_argument("feature_name", help="Feature flag name")
    feature_parser.add_argument("--user", help="User ID for feature targeting")
    
    args = parser.parse_args()
    
    if args.command is None:
        parser.print_help()
        sys.exit(1)
    
    # Initialize config manager
    config_manager.initialize(args.env)
    
    if args.command == "validate":
        validate_command(args)
    elif args.command == "template":
        template_command(args)
    elif args.command == "show":
        show_command(args)
    elif args.command == "feature":
        feature_command(args)


def validate_command(args):
    """Validate configuration files"""
    config_dir = Path(__file__).parent
    
    if args.config_file:
        # Validate single file
        config_file = Path(args.config_file)
        if not config_file.is_absolute():
            config_file = config_dir / config_file
        
        if validate_config_file(config_file):
            print(f"✓ {config_file} is valid")
            sys.exit(0)
        else:
            print(f"✗ {config_file} is invalid")
            sys.exit(1)
    else:
        # Validate all config files
        print("Validating all configuration files...")
        
        schemas_dir = config_dir / "schemas"
        all_valid = True
        
        # Validate YAML files
        for yaml_file in config_dir.rglob("*.yaml"):
            # Skip if in schemas directory
            if schemas_dir in yaml_file.parents:
                continue
            
            relative_path = yaml_file.relative_to(config_dir)
            if validate_config_file(yaml_file):
                print(f"  ✓ {relative_path}")
            else:
                print(f"  ✗ {relative_path}")
                all_valid = False
        
        if all_valid:
            print("\nAll configuration files are valid!")
            sys.exit(0)
        else:
            print("\nSome configuration files are invalid!")
            sys.exit(1)


def template_command(args):
    """Generate configuration template"""
    template_gen = ConfigTemplateGenerator(
        Path(__file__).parent / "schemas"
    )
    
    # Map config type to schema name
    type_map = {
        "base": "base_config",
        "environment": "environment_config",
        "agent": "agent_config",
        "feature": "feature_flags"
    }
    
    if args.config_type not in type_map:
        print(f"Unknown config type: {args.config_type}")
        sys.exit(1)
    
    try:
        template = template_gen.generate_template(
            type_map[args.config_type],
            include_comments=True
        )
        
        output = yaml.dump(template, default_flow_style=False, sort_keys=False)
        
        if args.output:
            output_file = Path(args.output)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            with open(output_file, 'w') as f:
                f.write(output)
            print(f"Template written to {args.output}")
        else:
            print(output)
    
    except Exception as e:
        print(f"Error generating template: {e}")
        sys.exit(1)


def show_command(args):
    """Show current configuration"""
    config = config_manager.raw_config
    
    if args.section:
        # Show specific section
        sections = args.section.split('.')
        current = config
        
        for section in sections:
            if section in current:
                current = current[section]
            else:
                print(f"Section not found: {args.section}")
                sys.exit(1)
        
        config_to_show = current
    else:
        # Show all config
        config_to_show = config
    
    # Mask sensitive values if requested
    if args.mask:
        config_to_show = mask_sensitive_config(config_to_show)
    
    # Output as YAML
    print(yaml.dump(config_to_show, default_flow_style=False, sort_keys=False))


def feature_command(args):
    """Check feature flag status"""
    is_enabled = config_manager.is_feature_enabled(
        args.feature_name,
        user_id=args.user
    )
    
    feature_config = config_manager.get_feature_flag(args.feature_name)
    
    if feature_config:
        print(f"Feature: {args.feature_name}")
        print(f"Enabled: {'✓' if is_enabled else '✗'}")
        print(f"Description: {feature_config.get('description', 'N/A')}")
        print(f"Rollout Percentage: {feature_config.get('rollout_percentage', 0)}%")
        
        if args.user:
            print(f"User: {args.user}")
            print(f"Access: {'Granted' if is_enabled else 'Denied'}")
    else:
        print(f"Feature not found: {args.feature_name}")
        sys.exit(1)


if __name__ == "__main__":
    main()