# Events
EVENT_NEW = "created_new_event"
EVENT_EMIT = "emitted_event"

# ERROR
EVENT_ERROR = "error_event"

# Config
EVENT_CONFIG_LOADED = "config_loaded"
EVENT_CONFIG_UPDATE = "config_updated"
EVENT_CONFIG_CHANGE_REQUESTED = "config_change_requested"

# Engine
ENGINE_PRE_UPDATE = "engine_pre_update"
ENGINE_UPDATE = "engine_update"
ENGINE_RENDER = "engine_render"

# System
WINDOW_STATE_UPDATED = "window_updated"
MONITORS_UPDATED = "monitors_info_updated"
MONITOR_CHANGED = "miku went out of one monitor"

# Character
# EVENT_POSITION_CHANGED = "position_changed"
EVENT_ON_FOCUS = "on_focus"
EVENT_FOCUS_LOST = "on_focus_lost"
EVENT_DRAG = "on_drag_by_mouse"
EVENT_DRAG_END = "ended_drag_by_mouse"
EVENT_CHARACTER_CLICKED = "character_clicked"
EVENT_WALKING_RIGHT = "walking_right"
EVENT_WALKING_LEFT = "walking_left"
EVENT_STOP_WALKING = "stop_walking"

# Render
EVENT_ASSET_LOADED = "asset_loaded"
EVENT_METADATA_ASSET_LOADED = "metadata_asset_loaded"
EVENT_CHARACTER_ANIMATION_CHANGED = "character_animation_changed"
EVENT_SPRITE_FRAME_CHANGED = "sprite_frame_changed"
EVENT_ON_PADDING_CHANGE = "character_padding_change"

# Context Menu
EVENT_CONTEXT_MENU_REQUESTED = "context_menu_requested"
EVENT_ACTION_REQUESTED_KILL = "action_requested_kill"
EVENT_ACTION_REQUESTED_KILL_ALL = "action_requested_kill_all"

# World
EVENT_SPAWN_REQUESTED = "spawn_requested"
EVENT_ENTITY_SPAWNED = "entity_spawned"
EVENT_ENTITY_DESPAWNED = "entity_despawned"

# Speech bubbles
EVENT_SPEECH_REQUESTED = "speech_requested"

# Random actions
EVENT_RANDOM_WALK_REQUESTED = "random_walk_requested"

# Another behavior (e.g. going for a leek) needs the character: stop interruptible actions
EVENT_ACTION_INTERRUPT_REQUESTED = "action_interrupt_requested"
