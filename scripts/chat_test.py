
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.bootstrap import FridayApplication
from app.automation import (
    NaturalLanguageCommandRouter,
    create_command_executor,
    create_default_application_registry,
)


def print_help():
    print("""
================ FRIDAY COMMANDS ================

CONVERSATION COMMANDS
/help                       Show all commands
/new [title]                Create a conversation
/list                       List saved conversations
/use <id>                   Switch conversation
/history                    Show active conversation history
/retry                      Retry the last unanswered message
/search <keyword>           Search conversations and messages
/rename <id> <new title>    Rename a conversation
/delete <id>                Delete a conversation
/export <id> <file.json>    Export a conversation
/import <file.json>         Import a conversation

LONG-TERM MEMORY COMMANDS
/remember <key> <information>   Save a long-term memory
/memories                       Show saved memories
/forget <key>                   Delete a specific memory
/clear-memories                 Delete all saved memories

GENERAL
/exit                       Exit FRIDAY

=================================================

Type a normal message to chat with FRIDAY.
""")


def print_conversations(manager):
    conversations = manager.list_conversations()

    if not conversations:
        print("\nNo saved conversations found.\n")
        return

    print("\nSAVED CONVERSATIONS")
    print("-" * 65)

    for conversation in conversations:
        active = (
            " [ACTIVE]"
            if conversation.id == manager.active_conversation_id
            else ""
        )

        print(f"Title: {conversation.title}{active}")
        print(f"ID: {conversation.id}")
        print(f"Updated: {conversation.updated_at}")
        print("-" * 65)


def print_history(manager):
    try:
        messages = manager.get_history()
    except RuntimeError:
        print("\nNo active conversation. Use /new first.\n")
        return

    if not messages:
        print("\nThis conversation has no messages yet.\n")
        return

    print("\nCONVERSATION HISTORY")
    print("-" * 65)

    for message in messages:
        print(f"{message.role.upper()}: {message.content}")

    print("-" * 65)


def search_conversations(manager, query):
    if not query.strip():
        print("\nUsage: /search <keyword>\n")
        return

    try:
        conversations = manager.search_conversations(query)
        messages = manager.search_messages(query)
    except (ValueError, AttributeError) as error:
        print(f"\nSearch error: {error}\n")
        return

    print(f"\nSEARCH RESULTS FOR: {query}")
    print("=" * 65)

    print("\nMATCHING CONVERSATIONS")

    if conversations:
        for conversation in conversations:
            print(f"\nTitle: {conversation.title}")
            print(f"ID: {conversation.id}")
    else:
        print("No matching conversations.")

    print("\nMATCHING MESSAGES")

    if messages:
        for message in messages:
            print(f"\nRole: {message.role.upper()}")
            print(f"Message: {message.content}")
            print(f"Conversation ID: {message.conversation_id}")
    else:
        print("No matching messages.")

    print("\n" + "=" * 65)


# --------------------------------------------------
# LONG-TERM MEMORY FUNCTIONS
# --------------------------------------------------

def print_memories(repository):
    memories = repository.get_all()

    if not memories:
        print("\nNo saved memories found.\n")
        return

    print("\nFRIDAY LONG-TERM MEMORIES")
    print("-" * 65)

    for memory in memories:
        print(f"Key: {memory.memory_key}")
        print(f"Category: {memory.category}")
        print(f"Information: {memory.content}")
        print("-" * 65)


def remember_information(repository, arguments):
    parts = arguments.split(maxsplit=1)

    if len(parts) != 2:
        print("\nUsage: /remember <key> <information>\n")
        return

    key, information = parts

    try:
        memory = repository.save(
            memory_key=key,
            content=information,
            category="general",
        )

        print(f"\nMemory saved: {memory.memory_key}\n")

    except (ValueError, TypeError) as error:
        print(f"\nUnable to save memory: {error}\n")


def forget_information(repository, arguments):
    if not arguments.strip():
        print("\nUsage: /forget <key>\n")
        return

    key = arguments.strip()

    try:
        deleted = repository.delete(key)

        if deleted:
            print(f"\nMemory '{key}' deleted.\n")
        else:
            print("\nMemory not found.\n")

    except (ValueError, TypeError) as error:
        print(f"\nUnable to delete memory: {error}\n")


def clear_memories(repository):
    confirmation = input(
        "Delete ALL saved memories permanently? (y/n): "
    ).strip().lower()

    if confirmation != "y":
        print("\nMemory deletion cancelled.\n")
        return

    try:
        count = repository.clear_all()
        print(f"\nDeleted {count} saved memories.\n")

    except Exception as error:
        print(f"\nUnable to clear memories: {error}\n")


# --------------------------------------------------
# COMMAND HANDLER
# --------------------------------------------------

def handle_command(command, app):
    manager = app.conversation_manager
    transfer = app.conversation_transfer
    memory_repository = app.user_memory_repository

    parts = command.strip().split(maxsplit=1)

    if not parts:
        return True

    action = parts[0].lower()
    arguments = parts[1].strip() if len(parts) > 1 else ""

    if action == "/help":
        print_help()

    elif action == "/new":
        title = arguments or "New Conversation"
        conversation = manager.start_conversation(title)

        print(f"\nCreated: {conversation.title}")
        print(f"ID: {conversation.id}\n")

    elif action == "/list":
        print_conversations(manager)

    elif action == "/use":
        if not arguments:
            print("\nUsage: /use <conversation_id>\n")
            return True

        try:
            conversation = manager.switch_conversation(arguments)
            print(f"\nSwitched to: {conversation.title}\n")

        except LookupError:
            print("\nConversation not found.\n")

    elif action == "/history":
        print_history(manager)

    elif action == "/retry":
        try:
            response = app.assistant.retry_last_response()
            print(f"\nFRIDAY: {response}\n")

        except RuntimeError as error:
            print(f"\nFRIDAY Error: {error}\n")

    elif action == "/search":
        search_conversations(manager, arguments)

    elif action == "/rename":
        rename_parts = arguments.split(maxsplit=1)

        if len(rename_parts) != 2:
            print("\nUsage: /rename <id> <new title>\n")
            return True

        try:
            conversation = manager.rename_conversation(
                rename_parts[0],
                rename_parts[1],
            )

            if conversation:
                print("\nConversation renamed successfully.\n")
            else:
                print("\nConversation not found.\n")

        except (ValueError, LookupError) as error:
            print(f"\nRename failed: {error}\n")

    elif action == "/delete":
        if not arguments:
            print("\nUsage: /delete <conversation_id>\n")
            return True

        confirmation = input(
            "Delete this conversation permanently? (y/n): "
        ).strip().lower()

        if confirmation != "y":
            print("\nDeletion cancelled.\n")
            return True

        try:
            deleted = manager.delete_conversation(arguments)

            if deleted:
                print("\nConversation deleted.\n")

                if manager.active_conversation_id is None:
                    conversation = manager.start_conversation()
                    print(
                        f"New active conversation: {conversation.id}\n"
                    )
            else:
                print("\nConversation not found.\n")

        except (ValueError, LookupError) as error:
            print(f"\nDelete failed: {error}\n")

    elif action == "/export":
        export_parts = arguments.split(maxsplit=1)

        if len(export_parts) != 2:
            print("\nUsage: /export <id> <file.json>\n")
            return True

        try:
            path = transfer.export_conversation(
                export_parts[0],
                export_parts[1],
            )

            print(f"\nConversation exported: {path}\n")

        except (LookupError, ValueError, OSError) as error:
            print(f"\nExport failed: {error}\n")

    elif action == "/import":
        if not arguments:
            print("\nUsage: /import <file.json>\n")
            return True

        try:
            conversation = transfer.import_conversation(arguments)

            print("\nConversation imported successfully.")
            print(f"Title: {conversation.title}")
            print(f"ID: {conversation.id}\n")

        except (ValueError, FileNotFoundError, OSError) as error:
            print(f"\nImport failed: {error}\n")

    # LONG-TERM MEMORY COMMANDS

    elif action == "/remember":
        remember_information(memory_repository, arguments)

    elif action == "/memories":
        print_memories(memory_repository)

    elif action == "/forget":
        forget_information(memory_repository, arguments)

    elif action == "/clear-memories":
        clear_memories(memory_repository)

    elif action == "/exit":
        return False

    else:
        print("\nUnknown command. Type /help for commands.\n")

    return True
# --------------------------------------------------
# NATURAL LANGUAGE AUTOMATION
# --------------------------------------------------

def process_user_message(message, assistant, command_router, command_executor):
    """
    Route recognized automation requests to the safe command executor.
    Send all other messages to the AI assistant.
    """

    action_request = command_router.route(message)

    if action_request is not None:
        result = command_executor.execute(action_request)
        print(f"\nFRIDAY: {result.message}\n")
        return

    response = assistant.respond(message)
    print(f"\nFRIDAY: {response}\n")

# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

def main():
    app = FridayApplication()
    application_registry = create_default_application_registry()

    command_router = NaturalLanguageCommandRouter(
    application_registry
)

    command_executor = create_command_executor(
    application_registry=application_registry
)

    try:
        app.start()

        print("\n" + "=" * 50)
        print("                 FRIDAY AI CHAT")
        print("=" * 50)
        print("FRIDAY is ready.")
        print("Type /help to see available commands.\n")

        while True:
            try:
                message = input("You: ").strip()

            except (EOFError, KeyboardInterrupt):
                print("\nExiting FRIDAY...")
                break

            if not message:
                continue

            if message.startswith("/"):
                should_continue = handle_command(message, app)

                if not should_continue:
                    break

                continue

            try:
               process_user_message(
                     message=message,
                    assistant=app.assistant,
                    command_router=command_router,
                    command_executor=command_executor,
    )

            except RuntimeError as error:
                print(f"\nFRIDAY Error: {error}\n")

            except Exception as error:
                print(f"\nFRIDAY processing error: {error}\n")

            except RuntimeError as error:
                print(f"\nFRIDAY Error: {error}\n")

    except Exception as error:
        print(f"\nFRIDAY startup error: {error}")

    finally:
        try:
            app.shutdown()
        except Exception as error:
            print(f"FRIDAY shutdown error: {error}")

        print("FRIDAY has stopped.")


if __name__ == "__main__":
    main()
