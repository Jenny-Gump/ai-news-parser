"""
Media Configuration Loader for AI News Parser

Handles loading and merging of media filter configurations from JSON files.
Supports global filters and source-specific overrides.
"""

import json
import logging
import os
from pathlib import Path
from typing import Dict, Any, Optional
from functools import lru_cache


class MediaConfigLoader:
    """Loads and manages media filter configurations from JSON files."""
    
    def __init__(self, config_base_path: Optional[str] = None):
        """
        Initialize the config loader.
        
        Args:
            config_base_path: Base path to configs directory. 
                            Defaults to 'configs/media_filters' relative to current directory.
        """
        if config_base_path is None:
            config_base_path = Path(__file__).parent / "configs" / "media_filters"
        
        self.config_path = Path(config_base_path)
        self.global_config_file = self.config_path / "global_filters.json"
        self.sources_config_dir = self.config_path / "sources"
        
        self.logger = logging.getLogger(__name__)
        
        # Validate config directory structure
        self._validate_config_structure()
    
    def _validate_config_structure(self):
        """Validate that required config files and directories exist."""
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config directory not found: {self.config_path}")
        
        if not self.global_config_file.exists():
            raise FileNotFoundError(f"Global config file not found: {self.global_config_file}")
        
        if not self.sources_config_dir.exists():
            self.logger.warning(f"Sources config directory not found: {self.sources_config_dir}")
            self.sources_config_dir.mkdir(parents=True, exist_ok=True)
    
    @lru_cache(maxsize=1)
    def load_global_config(self) -> Dict[str, Any]:
        """
        Load global media filter configuration.
        
        Returns:
            Dict containing global filter settings
            
        Raises:
            FileNotFoundError: If global config file doesn't exist
            json.JSONDecodeError: If config file is invalid JSON
        """
        try:
            with open(self.global_config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            # Validate required fields
            self._validate_global_config(config)
            
            self.logger.debug(f"Loaded global config: {len(config)} settings")
            return config
            
        except json.JSONDecodeError as e:
            self.logger.error(f"Invalid JSON in global config: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Error loading global config: {e}")
            raise
    
    @lru_cache(maxsize=128)
    def load_source_config(self, source_id: str) -> Optional[Dict[str, Any]]:
        """
        Load source-specific media filter configuration.
        
        Args:
            source_id: Identifier for the news source
            
        Returns:
            Dict containing source-specific settings, or None if no config exists
        """
        config_file = self.sources_config_dir / f"{source_id}.json"
        
        if not config_file.exists():
            self.logger.debug(f"No source config found for: {source_id}")
            return None
        
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            # Validate config structure
            self._validate_source_config(config, source_id)
            
            self.logger.debug(f"Loaded source config for {source_id}: {len(config)} settings")
            return config
            
        except json.JSONDecodeError as e:
            self.logger.error(f"Invalid JSON in source config {source_id}: {e}")
            return None
        except Exception as e:
            self.logger.error(f"Error loading source config {source_id}: {e}")
            return None
    
    def merge_configs(self, global_config: Dict[str, Any], 
                     source_config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Merge global and source-specific configurations.
        
        Source config takes precedence over global config for overlapping keys.
        List values are merged (source patterns added to global patterns).
        
        Args:
            global_config: Global filter configuration
            source_config: Source-specific configuration (optional)
            
        Returns:
            Merged configuration dictionary
        """
        if source_config is None:
            return global_config.copy()
        
        merged = global_config.copy()
        
        for key, value in source_config.items():
            if key == 'source_id' or key == 'description' or key == 'priority':
                # Metadata fields, keep source value
                merged[key] = value
            elif key in merged and isinstance(merged[key], list) and isinstance(value, list):
                # Merge lists (exclude_patterns, etc.)
                merged[key] = merged[key] + value
            else:
                # Override scalar values
                merged[key] = value
        
        self.logger.debug(f"Merged config: {len(merged)} total settings")
        return merged
    
    def get_config_for_source(self, source_id: str) -> Dict[str, Any]:
        """
        Get complete configuration for a specific source.
        
        Loads global config and merges with source-specific overrides.
        
        Args:
            source_id: Identifier for the news source
            
        Returns:
            Complete merged configuration for the source
        """
        global_config = self.load_global_config()
        source_config = self.load_source_config(source_id)
        
        return self.merge_configs(global_config, source_config)
    
    def list_available_sources(self) -> list[str]:
        """
        List all sources with available configurations.
        
        Returns:
            List of source IDs that have config files
        """
        if not self.sources_config_dir.exists():
            return []
        
        sources = []
        for config_file in self.sources_config_dir.glob("*.json"):
            sources.append(config_file.stem)
        
        return sorted(sources)
    
    def _validate_global_config(self, config: Dict[str, Any]):
        """Validate global configuration structure."""
        required_fields = ['exclude_patterns', 'max_per_article', 'min_width']
        
        for field in required_fields:
            if field not in config:
                raise ValueError(f"Missing required field in global config: {field}")
        
        # Validate data types
        if not isinstance(config['exclude_patterns'], list):
            raise ValueError("exclude_patterns must be a list")
        
        if not isinstance(config['max_per_article'], int) or config['max_per_article'] <= 0:
            raise ValueError("max_per_article must be a positive integer")
        
        if not isinstance(config['min_width'], int) or config['min_width'] <= 0:
            raise ValueError("min_width must be a positive integer")
    
    def _validate_source_config(self, config: Dict[str, Any], source_id: str):
        """Validate source-specific configuration structure."""
        # Check if source_id matches filename
        if 'source_id' in config and config['source_id'] != source_id:
            self.logger.warning(
                f"Source ID mismatch: file={source_id}, config={config['source_id']}"
            )
        
        # Validate list fields
        list_fields = ['exclude_patterns', 'exclude_domains', 'exclude_sizes', 
                      'exclude_extensions', 'exclude_mime_types', 'exclude_dimensions']
        
        for field in list_fields:
            if field in config and not isinstance(config[field], list):
                raise ValueError(f"{field} must be a list in source config {source_id}")
        
        # Validate numeric fields
        numeric_fields = ['max_per_article', 'min_width', 'min_file_size']
        
        for field in numeric_fields:
            if field in config:
                if not isinstance(config[field], int) or config[field] <= 0:
                    raise ValueError(f"{field} must be a positive integer in source config {source_id}")
    
    def reload_configs(self):
        """Clear cache and reload all configurations."""
        self.load_global_config.cache_clear()
        self.load_source_config.cache_clear()
        self.logger.info("Configuration cache cleared, configs will be reloaded")
    
    def get_config_summary(self) -> Dict[str, Any]:
        """
        Get summary of all available configurations.
        
        Returns:
            Dictionary with config statistics and available sources
        """
        try:
            global_config = self.load_global_config()
            available_sources = self.list_available_sources()
            
            summary = {
                'global_config_loaded': True,
                'global_patterns_count': len(global_config.get('exclude_patterns', [])),
                'available_sources': available_sources,
                'sources_count': len(available_sources),
                'config_path': str(self.config_path)
            }
            
            return summary
            
        except Exception as e:
            return {
                'global_config_loaded': False,
                'error': str(e),
                'config_path': str(self.config_path)
            }


# Convenience function for easy access
def get_media_config(source_id: str) -> Dict[str, Any]:
    """
    Convenience function to get media configuration for a source.
    
    Args:
        source_id: Identifier for the news source
        
    Returns:
        Complete configuration for the source
    """
    loader = MediaConfigLoader()
    return loader.get_config_for_source(source_id)


if __name__ == "__main__":
    # Test the configuration loader
    logging.basicConfig(level=logging.DEBUG)
    
    loader = MediaConfigLoader()
    
    print("Configuration Summary:")
    summary = loader.get_config_summary()
    for key, value in summary.items():
        print(f"  {key}: {value}")
    
    print("\nTesting source configs:")
    for source in loader.list_available_sources():
        config = loader.get_config_for_source(source)
        print(f"  {source}: {len(config)} settings")